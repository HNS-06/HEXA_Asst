"""
HEXA OS - WiFi Scanner
===========================
Scans for nearby WiFi networks, shows signal strength,
security types, channel information, and network details.
"""

import asyncio
import subprocess
import re
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class WiFiNetwork:
    """A discovered WiFi network."""
    ssid: str = ""
    bssid: str = ""
    signal_percent: int = 0
    signal_dbm: int = 0
    frequency: str = ""
    channel: int = 0
    security: str = ""
    security_type: str = ""
    auth: str = ""
    cipher: str = ""
    is_connected: bool = False
    is_hidden: bool = False
    band: str = ""

    def to_dict(self) -> dict:
        return {
            "ssid": self.ssid,
            "bssid": self.bssid,
            "signal_percent": self.signal_percent,
            "signal_dbm": self.signal_dbm,
            "frequency": self.frequency,
            "channel": self.channel,
            "security": self.security,
            "security_type": self.security_type,
            "auth": self.auth,
            "cipher": self.cipher,
            "is_connected": self.is_connected,
            "is_hidden": self.is_hidden,
            "band": self.band,
        }


class WiFiScanner:
    """Scans and manages WiFi networks on Windows.

    Capabilities:
    - Scan for available WiFi networks
    - Show signal strength and security info
    - Detect connected network
    - Show network profile details
    - Interface management
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.networks: list[WiFiNetwork] = []
        self._scanning = False
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the WiFi scanner."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("WiFi Scanner initialized")

    async def scan_networks(self) -> list[WiFiNetwork]:
        """Scan for available WiFi networks."""
        self._scanning = True
        self.networks.clear()

        try:
            # Use netsh to scan
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show networks mode=bssid',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
            output = stdout.decode(errors="replace")

            self.networks = self._parse_networks(output)

            # Check which network is connected
            connected = await self._get_connected_network()
            if connected:
                for net in self.networks:
                    if net.ssid == connected:
                        net.is_connected = True

            logger.info(f"WiFi scan complete: {len(self.networks)} networks found")
        except asyncio.TimeoutError:
            logger.warning("WiFi scan timed out")
        except Exception as e:
            logger.error(f"WiFi scan error: {e}")

        self._scanning = False
        return self.networks

    def _parse_networks(self, output: str) -> list[WiFiNetwork]:
        """Parse netsh output into WiFiNetwork objects."""
        networks = []
        current = None

        for line in output.split("\n"):
            line = line.strip()

            if line.startswith("SSID") and "BSSID" not in line:
                if current and current.ssid:
                    networks.append(current)
                ssid = line.split(":", 1)[-1].strip() if ":" in line else ""
                current = WiFiNetwork(ssid=ssid)
            elif line.startswith("BSSID") and current:
                current.bssid = line.split(":", 1)[-1].strip() if ":" in line else ""
            elif line.startswith("Signal") and current:
                pct_str = line.split(":", 1)[-1].strip().replace("%", "") if ":" in line else "0"
                try:
                    current.signal_percent = int(pct_str)
                except ValueError:
                    current.signal_percent = 0
                # Approximate dBm from percentage
                current.signal_dbm = int((current.signal_percent / 2) - 100)
            elif line.startswith("Frequency") and current:
                current.frequency = line.split(":", 1)[-1].strip() if ":" in line else ""
                if "5" in current.frequency:
                    current.band = "5 GHz"
                elif "2.4" in current.frequency:
                    current.band = "2.4 GHz"
                elif "6" in current.frequency:
                    current.band = "6 GHz"
            elif line.startswith("Channel") and current:
                ch_str = line.split(":", 1)[-1].strip() if ":" in line else "0"
                try:
                    current.channel = int(ch_str)
                except ValueError:
                    current.channel = 0
            elif line.startswith("Authentication") and current:
                current.auth = line.split(":", 1)[-1].strip() if ":" in line else ""
            elif line.startswith("Encryption") and current:
                current.cipher = line.split(":", 1)[-1].strip() if ":" in line else ""
            elif line.startswith("Security") and current:
                sec = line.split(":", 1)[-1].strip() if ":" in line else ""
                current.security_type = sec

        if current and current.ssid:
            networks.append(current)

        return networks

    async def _get_connected_network(self) -> Optional[str]:
        """Get the currently connected WiFi network SSID."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show interfaces',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            for line in output.split("\n"):
                if "SSID" in line and "BSSID" not in line:
                    ssid = line.split(":", 1)[-1].strip() if ":" in line else ""
                    if ssid:
                        return ssid
        except Exception:
            pass
        return None

    async def get_current_connection(self) -> dict:
        """Get details about the current WiFi connection."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show interfaces',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            info = {}
            for line in output.split("\n"):
                if ":" in line:
                    parts = line.split(":", 1)
                    key = parts[0].strip()
                    value = parts[1].strip()
                    if key and value:
                        info[key] = value

            return {
                "ssid": info.get("SSID", ""),
                "state": info.get("State", ""),
                "signal": info.get("Signal", ""),
                "receive_rate": info.get("Receive rate", ""),
                "transmit_rate": info.get("Transmit rate", ""),
                "channel": info.get("Channel", ""),
                "radio_type": info.get("Radio type", ""),
                "authentication": info.get("Authentication", ""),
                "encryption": info.get("Encryption", ""),
                "bssid": info.get("BSSID", ""),
            }
        except Exception as e:
            logger.error(f"Error getting WiFi connection info: {e}")
            return {}

    async def get_wifi_profiles(self) -> list[str]:
        """Get saved WiFi network profiles."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan show profiles',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            profiles = []
            for line in output.split("\n"):
                if "All User Profile" in line or "Profile" in line:
                    if ":" in line:
                        profile = line.split(":", 1)[-1].strip()
                        if profile:
                            profiles.append(profile)
            return profiles
        except Exception:
            return []

    async def get_profile_password(self, profile_name: str) -> Optional[str]:
        """Get the password for a saved WiFi profile."""
        try:
            proc = await asyncio.create_subprocess_shell(
                f'netsh wlan show profile name="{profile_name}" key=clear',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")

            for line in output.split("\n"):
                if "Key Content" in line and ":" in line:
                    return line.split(":", 1)[-1].strip()
        except Exception:
            pass
        return None

    async def disconnect(self) -> bool:
        """Disconnect from current WiFi network."""
        try:
            proc = await asyncio.create_subprocess_shell(
                'netsh wlan disconnect',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False

    async def connect_to_network(self, ssid: str, password: Optional[str] = None) -> bool:
        """Connect to a WiFi network."""
        try:
            if password:
                # Create a temporary profile XML
                profile_xml = f"""<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">
    <name>{ssid}</name>
    <SSIDConfig>
        <SSID>
            <name>{ssid}</name>
        </SSID>
    </SSIDConfig>
    <connectionType>ESS</connectionType>
    <connectionMode>manual</connectionMode>
    <MSM>
        <security>
            <authEncryption>
                <authentication>WPA2PSK</authentication>
                <encryption>AES</encryption>
                <useOneX>false</useOneX>
            </authEncryption>
            <sharedKey>
                <keyType>passPhrase</keyType>
                <protected>false</protected>
                <keyMaterial>{password}</keyMaterial>
            </sharedKey>
        </security>
    </MSM>
</WLANProfile>"""
                # Write profile and connect
                import tempfile
                import os
                with tempfile.NamedTemporaryFile(mode='w', suffix='.xml', delete=False) as f:
                    f.write(profile_xml)
                    profile_path = f.name

                try:
                    proc = await asyncio.create_subprocess_shell(
                        f'netsh wlan add profile filename="{profile_path}"',
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE,
                    )
                    await proc.communicate()
                finally:
                    os.unlink(profile_path)

            proc = await asyncio.create_subprocess_shell(
                f'netsh wlan connect name="{ssid}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception as e:
            logger.error(f"WiFi connect error: {e}")
            return False

    def get_status(self) -> dict:
        """Get scanner status."""
        return {
            "networks_found": len(self.networks),
            "scanning": self._scanning,
            "initialized": self._initialized,
        }
