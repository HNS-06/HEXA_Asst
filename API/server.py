"""
HEXA OS - API Server
========================
Local REST API for external integrations.
"""

import json
from typing import Optional
from loguru import logger

# Placeholder for FastAPI server
# Will be implemented in v1.1

class HEXAAPIServer:
    """Local REST API server for HEXA OS."""

    def __init__(self, core=None, host: str = "127.0.0.1", port: int = 8420) -> None:
        self.core = core
        self.host = host
        self.port = port
        self._running = False

    async def start(self) -> None:
        """Start the API server."""
        try:
            from fastapi import FastAPI
            import uvicorn

            app = FastAPI(title="HEXA OS API", version="1.0.0")

            @app.get("/api/status")
            async def status():
                return self.core.get_status() if self.core else {}

            @app.get("/api/system")
            async def system():
                return await self.core.system_status() if self.core else {}

            @app.post("/api/process")
            async def process(data: dict):
                return await self.core.process_input(data.get("input", "")) if self.core else {}

            self._running = True
            config = uvicorn.Config(app, host=self.host, port=self.port)
            server = uvicorn.Server(config)
            await server.serve()

        except ImportError:
            logger.warning("FastAPI/uvicorn not available, API server disabled")
        except Exception as e:
            logger.error(f"API server error: {e}")

    async def stop(self) -> None:
        """Stop the API server."""
        self._running = False
