"""
HEXA OS - Ollama Service Manager
====================================
Manages the lifecycle of the local Ollama service, including service health checks,
automatic daemon startup on Windows, and background pulling of default models.
"""

import asyncio
import os
import subprocess
from typing import Optional
from loguru import logger

try:
    import httpx
except ImportError:
    httpx = None


class OllamaService:
    """Manages the Ollama local daemon lifecycle and health."""

    def __init__(self, config=None) -> None:
        self.config = config
        self.url = "http://localhost:11434"
        self.default_model = "llama3.1"

        if config and hasattr(config, "llm"):
            self.url = getattr(config.llm, "ollama_url", "http://localhost:11434")
            self.default_model = getattr(config.llm, "default_model", "llama3.1")

        self._running = False

    async def is_running(self) -> bool:
        """Check if the Ollama service is reachable and responding."""
        if not httpx:
            logger.error("OllamaService: httpx is not installed.")
            return False
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(self.url)
                return response.status_code == 200
        except Exception:
            return False

    async def start(self) -> bool:
        """Attempt to start the Ollama daemon if it's not already running."""
        if await self.is_running():
            logger.info("Ollama service is already running.")
            self._running = True
            return True

        logger.info("Ollama is not running. Attempting to start the service...")
        
        # Resolve user name and potential installation paths on Windows
        user = os.getenv("USERNAME", os.getenv("USER", ""))
        possible_paths = [
            "ollama",  # System PATH command
            rf"C:\Users\{user}\AppData\Local\Programs\Ollama\ollama app.exe",
            rf"C:\Users\{user}\AppData\Local\Programs\Ollama\ollama.exe",
            r"C:\Program Files\Ollama\ollama.exe",
        ]

        started = False
        for path in possible_paths:
            resolved_path = path.replace("{user}", user)
            # Check if path exists (or is command lookup)
            if path == "ollama" or os.path.exists(resolved_path):
                try:
                    startupinfo = None
                    if os.name == "nt":
                        startupinfo = subprocess.STARTUPINFO()
                        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    
                    cmd = [resolved_path, "serve"]
                    subprocess.Popen(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        startupinfo=startupinfo,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
                    )
                    started = True
                    logger.info(f"Spawned Ollama background process using: '{resolved_path}'")
                    break
                except Exception as e:
                    logger.debug(f"Failed to start Ollama with path '{resolved_path}': {e}")

        if not started:
            logger.warning("Could not find Ollama executable or launch command. Please install Ollama from https://ollama.com")
            return False

        # Wait for service to become responsive (up to 30 seconds)
        for attempt in range(15):
            await asyncio.sleep(2.0)
            if await self.is_running():
                logger.info("Ollama service started successfully and is responsive.")
                self._running = True
                return True

        logger.error("Timed out waiting for Ollama service to start.")
        return False

    async def pull_model(self, model_name: Optional[str] = None) -> bool:
        """Pull the specified model if it doesn't already exist in Ollama."""
        model = model_name or self.default_model
        if not await self.is_running():
            logger.error("Ollama is not running. Cannot pull models.")
            return False

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.url.rstrip('/')}/api/tags")
                if response.status_code == 200:
                    models = [m["name"] for m in response.json().get("models", [])]
                    # Check for exact or default tagged matches
                    if model in models or f"{model}:latest" in models or any(m.startswith(model) for m in models):
                        logger.info(f"Model '{model}' is already present in Ollama.")
                        return True

            logger.info(f"Model '{model}' not found in Ollama. Pulling model in background (this may take a while)...")
            async with httpx.AsyncClient(timeout=600.0) as client:
                response = await client.post(
                    f"{self.url.rstrip('/')}/api/pull",
                    json={"name": model, "stream": False}
                )
                if response.status_code == 200:
                    logger.info(f"Successfully pulled model '{model}'.")
                    return True
                else:
                    logger.error(f"Failed to pull model '{model}': {response.text}")
                    return False
        except Exception as e:
            logger.error(f"Error checking/pulling model '{model}': {e}")
            return False

    async def get_health_status(self) -> dict:
        """Retrieve complete service health status."""
        running = await self.is_running()
        status = {
            "service": "Ollama",
            "running": running,
            "url": self.url,
            "default_model": self.default_model,
            "models": []
        }
        
        if running and httpx:
            try:
                async with httpx.AsyncClient(timeout=2.0) as client:
                    response = await client.get(f"{self.url.rstrip('/')}/api/tags")
                    if response.status_code == 200:
                        status["models"] = [m["name"] for m in response.json().get("models", [])]
            except Exception as e:
                logger.debug(f"Failed to retrieve Ollama model list: {e}")

        return status
