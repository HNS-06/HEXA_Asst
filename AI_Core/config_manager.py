"""
HEXA OS - Configuration Manager
==================================
Centralized configuration management with hot-reload support.
Loads from TOML, environment variables, and CLI overrides.
"""

import os
import toml
import asyncio
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class AIConfig:
    default_model: str = "llama3.1"
    fallback_model: str = "phi3"
    embedding_model: str = "all-MiniLM-L6-v2"
    max_context_length: int = 8192
    temperature: float = 0.7
    top_p: float = 0.9
    gpu_enabled: bool = True
    quantization: str = "4bit"


@dataclass
class VoiceConfig:
    wake_word: str = "HEXA"
    wake_word_sensitivity: float = 0.5
    stt_engine: str = "faster-whisper"
    tts_engine: str = "piper"
    tts_voice: str = "en_US-lessac-medium"
    sample_rate: int = 16000
    chunk_size: int = 1024
    vad_threshold: float = 0.5
    silence_timeout_ms: int = 1500


@dataclass
class VisionConfig:
    screenshot_interval_ms: int = 2000
    ocr_engine: str = "paddleocr"
    yolo_model: str = "yolov8n"
    enable_face_detection: bool = False
    enable_gesture_recognition: bool = False


@dataclass
class AutomationConfig:
    clipboard_monitor: bool = True
    clipboard_interval_ms: int = 500
    max_concurrent_tasks: int = 10
    task_timeout_seconds: int = 300
    safe_mode: bool = True


@dataclass
class MemoryConfig:
    conversation_limit: int = 100
    long_term_enabled: bool = True
    embedding_enabled: bool = True
    memory_cleanup_days: int = 90
    max_memories_per_category: int = 10000


@dataclass
class SecurityConfig:
    encryption_enabled: bool = True
    audit_logging: bool = True
    permission_system: bool = True
    plugin_sandbox: bool = True
    max_plugin_permissions: int = 10
    voice_auth_enabled: bool = False
    emergency_shutdown_key: str = "ctrl+alt+shift+q"


@dataclass
class MonitoringConfig:
    cpu_alert_threshold: int = 85
    ram_alert_threshold: int = 80
    disk_alert_threshold: int = 90
    battery_alert_threshold: int = 20
    temperature_alert_threshold: int = 80
    monitoring_interval_seconds: int = 5


@dataclass
class SystemConfig:
    name: str = "HEXA OS"
    version: str = "1.0.0"
    build: str = "2026.06.27"
    log_level: str = "INFO"
    data_dir: str = "~/.HEXA"
    plugins_dir: str = "./Plugins"
    models_dir: str = "./Models"
    database_path: str = "./Database/HEXA.db"
    vector_db_path: str = "./Database/vectors"


@dataclass
class SchedulerConfig:
    max_concurrent_jobs: int = 50
    job_timeout_seconds: int = 600


@dataclass
class DeveloperConfig:
    detect_ides: bool = True
    auto_open_terminal: bool = True
    auto_explain_errors: bool = True
    git_integration: bool = True
    docker_integration: bool = True


@dataclass
class APIConfig:
    server_host: str = "127.0.0.1"
    server_port: int = 8420
    api_key_enabled: bool = False


@dataclass
class NotificationConfig:
    desktop_notifications: bool = True
    sound_notifications: bool = False
    notification_timeout_seconds: int = 5
    max_notifications: int = 50


@dataclass
class NetworkConfig:
    online_mode: bool = True
    fallback_to_offline: bool = True
    request_timeout_seconds: int = 30
    max_retries: int = 3


@dataclass
class LLMConfig:
    provider: str = "ollama"  # ollama, openai, anthropic
    ollama_url: str = "http://localhost:11434"
    openai_api_key: str = ""
    default_model: str = "llama3.1"
    embedding_model: str = "nomic-embed-text"
    timeout_seconds: int = 30
    max_retries: int = 3



class HEXAConfig:
    """Singleton configuration manager for HEXA OS."""

    _instance: Optional["HEXAConfig"] = None
    _loaded: bool = False

    def __new__(cls) -> "HEXAConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if hasattr(self, "_loaded") and self._loaded:
            return
        self.system = SystemConfig()
        self.ai = AIConfig()
        self.voice = VoiceConfig()
        self.vision = VisionConfig()
        self.automation = AutomationConfig()
        self.memory = MemoryConfig()
        self.security = SecurityConfig()
        self.monitoring = MonitoringConfig()
        self.scheduler = SchedulerConfig()
        self.developer = DeveloperConfig()
        self.api = APIConfig()
        self.notifications = NotificationConfig()
        self.network = NetworkConfig()
        self.llm = LLMConfig()
        self._config_path: Path = Path("config.toml")
        self._watchers: list = []
        self._loaded = True

    @property
    def data_dir(self) -> Path:
        """Expand and return the data directory path."""
        return Path(os.path.expanduser(self.system.data_dir))

    def load(self, config_path: Optional[str] = None) -> None:
        """Load configuration from TOML file."""
        if config_path:
            self._config_path = Path(config_path)

        if not self._config_path.exists():
            logger.warning(f"Config file not found: {self._config_path}, using defaults")
            return

        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                data = toml.load(f)

            self._apply_dict(data)
            self._apply_env_overrides()
            logger.info(f"Configuration loaded from {self._config_path}")
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")

    def _apply_dict(self, data: dict) -> None:
        """Apply a dictionary to configuration sections."""
        section_map = {
            "system": self.system,
            "ai": self.ai,
            "voice": self.voice,
            "vision": self.vision,
            "automation": self.automation,
            "memory": self.memory,
            "security": self.security,
            "monitoring": self.monitoring,
            "scheduler": self.scheduler,
            "developer": self.developer,
            "api": self.api,
            "notifications": self.notifications,
            "network": self.network,
            "llm": self.llm,
        }

        for section_name, section_obj in section_map.items():
            if section_name in data:
                for key, value in data[section_name].items():
                    if hasattr(section_obj, key):
                        setattr(section_obj, key, value)

    def _apply_env_overrides(self) -> None:
        """Override config values with environment variables."""
        prefix = "HEXA_"
        section_map = {
            "system": self.system,
            "ai": self.ai,
            "voice": self.voice,
            "vision": self.vision,
            "automation": self.automation,
            "memory": self.memory,
            "security": self.security,
            "monitoring": self.monitoring,
            "api": self.api,
            "network": self.network,
            "llm": self.llm,
        }

        for env_key, env_val in os.environ.items():
            if not env_key.startswith(prefix):
                continue
            parts = env_key[len(prefix):].lower().split("_", 1)
            if len(parts) == 2:
                section_name, attr_name = parts
                if section_name in section_map:
                    obj = section_map[section_name]
                    if hasattr(obj, attr_name):
                        current = getattr(obj, attr_name)
                        try:
                            if isinstance(current, bool):
                                value = env_val.lower() in ("true", "1", "yes")
                            elif isinstance(current, int):
                                value = int(env_val)
                            elif isinstance(current, float):
                                value = float(env_val)
                            else:
                                value = env_val
                            setattr(obj, attr_name, value)
                        except (ValueError, TypeError):
                            logger.warning(f"Invalid env override: {env_key}={env_val}")

    def get(self, section: str, key: str) -> Any:
        """Get a configuration value by section and key."""
        section_map = {
            "system": self.system,
            "ai": self.ai,
            "voice": self.voice,
            "vision": self.vision,
            "automation": self.automation,
            "memory": self.memory,
            "security": self.security,
            "monitoring": self.monitoring,
            "scheduler": self.scheduler,
            "developer": self.developer,
            "api": self.api,
            "notifications": self.notifications,
            "network": self.network,
            "llm": self.llm,
        }
        obj = section_map.get(section)
        if obj and hasattr(obj, key):
            return getattr(obj, key)
        return None

    def set(self, section: str, key: str, value: Any) -> None:
        """Set a configuration value."""
        section_map = {
            "system": self.system,
            "ai": self.ai,
            "voice": self.voice,
            "vision": self.vision,
            "automation": self.automation,
            "memory": self.memory,
            "security": self.security,
            "monitoring": self.monitoring,
            "scheduler": self.scheduler,
            "developer": self.developer,
            "api": self.api,
            "notifications": self.notifications,
            "network": self.network,
            "llm": self.llm,
        }
        obj = section_map.get(section)
        if obj and hasattr(obj, key):
            setattr(obj, key, value)
            self._notify_watchers(section, key, value)

    def save(self) -> None:
        """Save current configuration to TOML file."""
        data = {}
        section_map = {
            "system": self.system,
            "ai": self.ai,
            "voice": self.voice,
            "vision": self.vision,
            "automation": self.automation,
            "memory": self.memory,
            "security": self.security,
            "monitoring": self.monitoring,
            "scheduler": self.scheduler,
            "developer": self.developer,
            "api": self.api,
            "notifications": self.notifications,
            "network": self.network,
            "llm": self.llm,
        }

        for section_name, section_obj in section_map.items():
            data[section_name] = {}
            for attr_name in vars(section_obj):
                if not attr_name.startswith("_"):
                    data[section_name][attr_name] = getattr(section_obj, attr_name)

        with open(self._config_path, "w", encoding="utf-8") as f:
            toml.dump(data, f)
        logger.info(f"Configuration saved to {self._config_path}")

    def register_watcher(self, callback) -> None:
        """Register a callback for config changes."""
        self._watchers.append(callback)

    def _notify_watchers(self, section: str, key: str, value: Any) -> None:
        """Notify all watchers of a config change."""
        for watcher in self._watchers:
            try:
                watcher(section, key, value)
            except Exception as e:
                logger.error(f"Config watcher error: {e}")

    def to_dict(self) -> dict:
        """Export entire configuration as a dictionary."""
        return {
            "system": self.system.__dict__,
            "ai": self.ai.__dict__,
            "voice": self.voice.__dict__,
            "vision": self.vision.__dict__,
            "automation": self.automation.__dict__,
            "memory": self.memory.__dict__,
            "security": self.security.__dict__,
            "monitoring": self.monitoring.__dict__,
            "scheduler": self.scheduler.__dict__,
            "developer": self.developer.__dict__,
            "api": self.api.__dict__,
            "notifications": self.notifications.__dict__,
            "network": self.network.__dict__,
            "llm": self.llm.__dict__,
        }


# Global configuration instance
config = HEXAConfig()
