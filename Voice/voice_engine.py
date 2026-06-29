"""
HEXA OS - Voice Engine
==========================
Handles wake word detection, speech-to-text, and text-to-speech.
Uses Silero for VAD, Faster Whisper for STT, and Piper for TTS.
"""

import asyncio
import queue
import struct
import time
from pathlib import Path
from typing import Optional, Callable, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class VoiceState(Enum):
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    WAKE_WORD_DETECTED = "wake_word_detected"


@dataclass
class AudioConfig:
    sample_rate: int = 16000
    chunk_size: int = 1024
    channels: int = 1
    format: str = "int16"
    vad_threshold: float = 0.5
    silence_timeout_ms: int = 1500
    wake_word: str = "HEXA"
    wake_word_sensitivity: float = 0.5


@dataclass
class VoiceCommand:
    """Represents a detected voice command."""
    text: str
    confidence: float = 0.0
    language: str = "en"
    timestamp: datetime = field(default_factory=datetime.now)
    duration_ms: float = 0.0
    is_wake_word: bool = False


class VoiceEngine:
    """Manages all voice interactions for HEXA OS.

    Components:
    - Wake word detection (low CPU, always-on)
    - Voice Activity Detection (VAD)
    - Speech-to-Text (Faster Whisper)
    - Text-to-Speech (Piper)
    - Audio I/O management
    """

    def __init__(self, config=None) -> None:
        self.config = config
        self.audio_config = AudioConfig()
        if config:
            self.audio_config.wake_word = config.voice.wake_word
            self.audio_config.sample_rate = config.voice.sample_rate
            self.audio_config.vad_threshold = config.voice.vad_threshold
            self.audio_config.silence_timeout_ms = config.voice.silence_timeout_ms

        self.state = VoiceState.IDLE
        self._stt_model = None
        self._tts_model = None
        self._vad_model = None
        self._wake_word_model = None
        self._audio_stream = None
        self._command_queue: queue.Queue = queue.Queue()
        self._callbacks: list[Callable] = []
        self._initialized = False
        self._listening = False
        self._speaking = False

    async def initialize(self) -> None:
        """Initialize all voice components."""
        if self._initialized:
            return

        await self._init_vad()
        await self._init_stt()
        await self._init_tts()
        self._initialized = True
        logger.info("Voice Engine initialized")

    async def _init_vad(self) -> None:
        """Initialize Voice Activity Detection."""
        try:
            import torch
            model, utils = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                trust_repo=True,
            )
            self._vad_model = model
            self._vad_get_speech_timestamps = utils[0]
            logger.info("Silero VAD loaded")
        except Exception as e:
            logger.warning(f"VAD not available: {e}")

    async def _init_stt(self) -> None:
        """Initialize Speech-to-Text engine."""
        try:
            from faster_whisper import WhisperModel

            model_size = "base"  # Options: tiny, base, small, medium, large-v3
            self._stt_model = WhisperModel(
                model_size,
                device="cuda" if self._cuda_available() else "cpu",
                compute_type="float16" if self._cuda_available() else "int8",
            )
            logger.info(f"Whisper model loaded: {model_size}")
        except Exception as e:
            logger.warning(f"STT not available: {e}")

    async def _init_tts(self) -> None:
        """Initialize Text-to-Speech engine."""
        try:
            # Try Piper TTS
            import subprocess
            result = subprocess.run(
                ["piper", "--version"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                self._tts_model = "piper"
                logger.info("Piper TTS available")
                return
        except Exception:
            pass

        try:
            # Fallback to pyttsx3
            import pyttsx3
            self._tts_model = pyttsx3.init()
            self._tts_model.setProperty("rate", 175)
            self._tts_model.setProperty("volume", 0.9)
            logger.info("pyttsx3 TTS loaded as fallback")
        except Exception as e:
            logger.warning(f"TTS not available: {e}")

    def _cuda_available(self) -> bool:
        """Check if CUDA is available."""
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False

    # â”€â”€ Wake Word Detection â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def listen_for_wake_word(self, callback: Optional[Callable] = None) -> None:
        """Start listening for the wake word."""
        if callback:
            self._callbacks.append(callback)

        self._listening = True
        self.state = VoiceState.IDLE
        logger.info(f"Listening for wake word: '{self.audio_config.wake_word}'")

        try:
            import sounddevice as sd
            import queue as q

            audio_queue = q.Queue(maxsize=200)

            def audio_callback(indata, frames, time_info, status):
                try:
                    audio_queue.put_nowait(bytes(indata))
                except q.Full:
                    pass  # Drop frame if queue full

            with sd.RawInputStream(
                samplerate=self.audio_config.sample_rate,
                blocksize=self.audio_config.chunk_size,
                dtype="int16",
                channels=1,
                callback=audio_callback,
            ):
                while self._listening:
                    try:
                        # Non-blocking get with short timeout
                        try:
                            data = audio_queue.get_nowait()
                        except q.Empty:
                            await asyncio.sleep(0.01)
                            continue

                        if await self._check_wake_word(data):
                            self.state = VoiceState.WAKE_WORD_DETECTED
                            logger.info("Wake word detected!")
                            await self._notify_callbacks("wake_word_detected")
                            command = await self._listen_for_command()
                            if command:
                                await self._notify_callbacks("command_received", command)
                            self.state = VoiceState.IDLE
                            # Clear buffer after command
                            self._wake_buffer = b""

                    except Exception as e:
                        logger.error(f"Wake word listener error: {e}")
                        await asyncio.sleep(0.1)

        except ImportError:
            logger.warning("sounddevice not available, voice input disabled")
        except Exception as e:
            logger.warning(f"Voice listener not available: {e}")
            self._listening = False

    async def _check_wake_word(self, audio_data: bytes) -> bool:
        """Check if audio contains the wake word by accumulating chunks."""
        # Accumulate audio in a buffer - Whisper needs ~1-2s minimum
        if not hasattr(self, '_wake_buffer'):
            self._wake_buffer = b""
            self._wake_buffer_limit = self.audio_config.sample_rate * 2 * 2  # 2 seconds of int16

        self._wake_buffer += audio_data

        # Only transcribe when we have enough audio (~2 seconds)
        if len(self._wake_buffer) < self._wake_buffer_limit:
            return False

        # Take the buffer and reset
        buffer_to_check = self._wake_buffer
        self._wake_buffer = b""

        try:
            import numpy as np

            audio_np = np.frombuffer(buffer_to_check, dtype=np.int16).astype(np.float32) / 32768.0

            # VAD check first - skip if no speech detected
            if self._vad_model:
                try:
                    import torch
                    audio_tensor = torch.from_numpy(audio_np)
                    speech_prob = self._vad_model(audio_tensor, self.audio_config.sample_rate).item()
                    if speech_prob < self.audio_config.vad_threshold:
                        return False
                except Exception:
                    pass  # VAD failed, continue anyway

            if self._stt_model:
                segments, _ = self._stt_model.transcribe(
                    audio_np,
                    language="en",
                    beam_size=1,
                    vad_filter=True,
                )
                for segment in segments:
                    text = segment.text.lower().strip()
                    wake = self.audio_config.wake_word.lower()
                    if wake in text:
                        return True

            return False
        except Exception as e:
            logger.debug(f"Wake word check error: {e}")
            return False

    # â”€â”€ Speech-to-Text â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def _listen_for_command(self, timeout_seconds: float = 10.0) -> Optional[VoiceCommand]:
        """Listen for a voice command after wake word detection."""
        self.state = VoiceState.LISTENING
        logger.info("Listening for command...")

        try:
            import sounddevice as sd
            import numpy as np

            audio_chunks = []
            start_time = time.time()
            last_speech_time = time.time()

            def audio_callback(indata, frames, time_info, status):
                audio_chunks.append(bytes(indata))

            with sd.RawInputStream(
                samplerate=self.audio_config.sample_rate,
                blocksize=self.audio_config.chunk_size,
                dtype="int16",
                channels=1,
                callback=audio_callback,
            ):
                while time.time() - start_time < timeout_seconds:
                    await asyncio.sleep(0.05)

                    if audio_chunks:
                        # Check for silence
                        latest = audio_chunks[-1]
                        energy = sum(abs(b) for b in latest) / len(latest)
                        if energy > 10:
                            last_speech_time = time.time()

                    # Silence timeout
                    if time.time() - last_speech_time > self.audio_config.silence_timeout_ms / 1000:
                        if len(audio_chunks) > 2:
                            break

            if not audio_chunks:
                return None

            # Combine audio chunks
            full_audio = b"".join(audio_chunks)
            audio_np = np.frombuffer(full_audio, dtype=np.int16).astype(np.float32) / 32768.0

            duration_ms = len(audio_np) / self.audio_config.sample_rate * 1000

            # Transcribe
            text, confidence = await self._transcribe(audio_np)

            if text:
                command = VoiceCommand(
                    text=text,
                    confidence=confidence,
                    duration_ms=duration_ms,
                )
                self.state = VoiceState.PROCESSING
                logger.info(f"Command: '{text}' (conf={confidence:.2f})")
                return command

            return None

        except Exception as e:
            logger.error(f"Command listening error: {e}")
            return None

    async def _transcribe(self, audio: Any) -> tuple[str, float]:
        """Transcribe audio to text."""
        if not self._stt_model:
            return "", 0.0

        try:
            segments, info = self._stt_model.transcribe(
                audio,
                language="en",
                beam_size=5,
                vad_filter=True,
            )

            text_parts = []
            avg_confidence = 0.0
            count = 0

            for segment in segments:
                text_parts.append(segment.text.strip())
                avg_confidence += 1.0  # segments don't have per-word confidence easily
                count += 1

            full_text = " ".join(text_parts).strip()
            confidence = avg_confidence / max(count, 1)

            return full_text, confidence

        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return "", 0.0

    async def transcribe_audio_file(self, file_path: str) -> Optional[VoiceCommand]:
        """Transcribe an audio file."""
        if not self._stt_model:
            return None

        try:
            segments, info = self._stt_model.transcribe(file_path, language="en")
            text = " ".join(s.text.strip() for s in segments)
            return VoiceCommand(
                text=text,
                confidence=1.0,
                language=info.language,
            )
        except Exception as e:
            logger.error(f"File transcription error: {e}")
            return None

    # â”€â”€ Text-to-Speech â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def speak(self, text: str, voice: Optional[str] = None, interrupt: bool = True) -> bool:
        """Convert text to speech and play it."""
        if self._speaking and not interrupt:
            return False

        self.state = VoiceState.SPEAKING
        self._speaking = True

        try:
            if self._tts_model == "piper":
                await self._speak_piper(text, voice)
            elif hasattr(self._tts_model, "say"):
                await self._speak_pyttsx3(text)
            else:
                logger.warning("No TTS engine available")
                return False

            self._speaking = False
            self.state = VoiceState.IDLE
            return True

        except Exception as e:
            logger.error(f"TTS error: {e}")
            self._speaking = False
            self.state = VoiceState.IDLE
            return False

    async def _speak_piper(self, text: str, voice: Optional[str] = None) -> None:
        """Speak using Piper TTS."""
        import subprocess
        import tempfile
        import os

        voice_name = voice or self.config.voice.tts_voice if self.config else "en_US-lessac-medium"

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            temp_path = f.name

        try:
            process = await asyncio.create_subprocess_exec(
                "piper",
                "--model", voice_name,
                "--output_file", temp_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await process.communicate(input=text.encode())

            if os.path.exists(temp_path):
                import soundfile as sf
                import sounddevice as sd

                data, samplerate = sf.read(temp_path)
                sd.play(data, samplerate)
                sd.wait()
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    async def _speak_pyttsx3(self, text: str) -> None:
        """Speak using pyttsx3."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._tts_model.say, text)
        await loop.run_in_executor(None, self._tts_model.runAndWait)

    def stop_speaking(self) -> None:
        """Stop current speech output."""
        try:
            import sounddevice as sd
            sd.stop()
        except Exception:
            pass
        self._speaking = False
        self.state = VoiceState.IDLE

    # â”€â”€ Callbacks â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def _notify_callbacks(self, event: str, data: Any = None) -> None:
        """Notify registered callbacks of voice events."""
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, data)
                else:
                    callback(event, data)
            except Exception as e:
                logger.error(f"Voice callback error: {e}")

    def register_callback(self, callback: Callable) -> None:
        """Register a callback for voice events."""
        self._callbacks.append(callback)

    def stop_listening(self) -> None:
        """Stop listening for wake word."""
        self._listening = False
        self.state = VoiceState.IDLE

    def get_status(self) -> dict:
        """Get voice engine status."""
        return {
            "state": self.state.value,
            "stt_available": self._stt_model is not None,
            "tts_available": self._tts_model is not None,
            "vad_available": self._vad_model is not None,
            "wake_word": self.audio_config.wake_word,
            "speaking": self._speaking,
            "listening": self._listening,
        }
