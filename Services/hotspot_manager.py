"""
HEXA OS - Hotspot Manager
==============================
Creates and manages mobile hotspot on Windows.
Configures SSID, password, band, and connected clients.
"""

import asyncio
import subprocess
import re
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class HotspotStatus:
    """Current hotspot status."""
    is_active: bool = False
    ssid: str = ""
    password: str = ""
    band: str = "2.4GHz"
    max_clients: int = 10
    connected_clients: list[dict] = field(default_factory=list)
    interface: str = ""
    started_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "is_active": self.is_active,
            "ssid": self.ssid,
            "password": self.password,
            "band": self.band,
            "max_clients": self.max_clients,
            "connected_clients": self.connected_clients,
            "interface": self.interface,
            "started_at": self.started_at.isoformat() if self.started_at else None,
        }


class HotspotManager:
    """Manages Windows Mobile Hotspot.

    Capabilities:
    - Start/stop hosted network
    - Configure SSID and password
    - Monitor connected clients
    - Band selection (2.4GHz / 5GHz)
    - Client management
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.status = HotspotStatus()
        self._monitor_task: Optional[asyncio.Task] = None
        self._monitoring = False
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the hotspot manager."""
        if self._initialized:
            return
        await self._check_status()
        self._initialized = True
        logger.info("Hotspot Manager initialized")

    async def _check_status(self) -> None:
        """Check current hotspot status."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show hostednetwork',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            self.status.is_active = "Started" in output
            self.status.interface = self._extract_value(output, "Hosted network settings")

            # Extract SSID and password from settings
            settings_proc = await asyncio.create_subprocess_shell(
                'netsh wlan show hostednetwork settings',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            settings_out, _ = await settings_proc.communicate()
            settings_text = settings_out.decode(errors="replace")

            self.status.ssid = self._extract_value(settings_text, "SSID name") or "HEXA_Hotspot"

        except Exception as e:
            logger.warning(f"Hotspot status check error: {e}")

    def _extract_value(self, output: str, key: str) -> str:
        """Extract a value from netsh output."""
        for line in output.split("\n"):
            if key in line and ":" in line:
                return line.split(":", 1)[-1].strip().strip('"')
        return ""

    async def start(
        self,
        ssid: str = "HEXA_Hotspot",
        password: Optional[str] = None,
        max_clients: int = 10,
        band: str = "2.4GHz",
    ) -> HotspotStatus:
        """Start the mobile hotspot."""
        if self.status.is_active:
            logger.warning("Hotspot is already active")
            return self.status

        try:
            # Configure hosted network
            if password is None:
                import secrets
                password = secrets.token_urlsafe(12)[:16]

            # Set up hosted network
            config_cmd = (
                f'netsh wlan set hostednetwork mode=allow '
                f'ssid="{ssid}" key="{password}"'
            )
            proc = await asyncio.create_subprocess_shell(
                config_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()

            # Start hosted network
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan start hostednetwork',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            output = stdout.decode(errors="replace")

            if "started" in output.lower() or proc.returncode == 0:
                self.status.is_active = True
                self.status.ssid = ssid
                self.status.password = password
                self.status.max_clients = max_clients
                self.status.band = band
                self.status.started_at = datetime.now()

                # Enable Internet Connection Sharing
                await self._enable_ics()

                # Start monitoring
                self._monitoring = True
                self._monitor_task = asyncio.create_task(self._monitor_loop())

                logger.info(f"Hotspot started: {ssid}")
            else:
                logger.error(f"Failed to start hotspot: {output}")

        except Exception as e:
            logger.error(f"Hotspot start error: {e}")

        return self.status

    async def stop(self) -> bool:
        """Stop the mobile hotspot."""
        try:
            self._monitoring = False
            if self._monitor_task:
                self._monitor_task.cancel()
                try:
                    await self._monitor_task
                except asyncio.CancelledError:
                    pass

            proc = await asyncio.create_subprocess_shell(
                'netsh wlan stop hostednetwork',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()

            self.status.is_active = False
            self.status.connected_clients.clear()
            self.status.started_at = None

            logger.info("Hotspot stopped")
            return True
        except Exception as e:
            logger.error(f"Hotspot stop error: {e}")
            return False

    async def _enable_ics(self) -> None:
        """Enable Internet Connection Sharing for the hotspot."""
        try:
            # This requires admin privileges
            proc = await asyncio.create_subprocess_shell(
                'netsh advfirewall set allprofiles settings stateblock',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
        except Exception:
            pass

    async def _monitor_loop(self) -> None:
        """Monitor connected clients."""
        while self._monitoring:
            try:
                await self._update_clients()
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.warning(f"Hotspot monitor error: {e}")
                await asyncio.sleep(5)

    async def _update_clients(self) -> None:
        """Update list of connected clients."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show hostednetwork',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            clients = []
            in_clients = False
            for line in output.split("\n"):
                if "Client" in line and "MAC" in line:
                    in_clients = True
                    continue
                if in_clients and line.strip():
                    parts = line.split()
                    if len(parts) >= 3:
                        clients.append({
                            "mac": parts[0],
                            "authentication": parts[1] if len(parts) > 1 else "",
                            "state": parts[2] if len(parts) > 2 else "",
                        })

            self.status.connected_clients = clients
        except Exception:
            pass

    async def get_status(self) -> dict:
        """Get current hotspot status."""
        await self._check_status()
        return self.status.to_dict()

    async def set_ssid(self, ssid: str) -> bool:
        """Change hotspot SSID."""
        try:
            proc = await asyncio.create_subprocess_shell(
                f'netsh wlan set hostednetwork mode=allow ssid="{ssid}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            self.status.ssid = ssid
            return True
        except Exception:
            return False

    async def set_password(self, password: str) -> bool:
        """Change hotspot password."""
        try:
            proc = await asyncio.create_subprocess_shell(
                f'netsh wlan set hostednetwork mode=allow key="{password}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            self.status.password = password
            return True
        except Exception:
            return False

    async def get_connected_clients(self) -> list[dict]:
        """Get list of connected clients."""
        await self._update_clients()
        return self.status.connected_clients

    def get_status_info(self) -> dict:
        """Get manager status without async."""
        return {
            "active": self.status.is_active,
            "ssid": self.status.ssid,
            "clients": len(self.status.connected_clients),
            "initialized": self._initialized,
        }
