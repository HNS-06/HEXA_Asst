"""
HEXA OS - Network Scanner
==============================
Scans the local network for connected devices, detects open ports,
identifies device types, and provides network topology information.
"""

import asyncio
import socket
import struct
import time
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class NetworkDevice:
    """A discovered network device."""
    ip: str = ""
    hostname: str = ""
    mac: str = ""
    vendor: str = ""
    is_online: bool = True
    open_ports: list[int] = field(default_factory=list)
    device_type: str = "unknown"
    response_time_ms: float = 0.0
    last_seen: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "ip": self.ip,
            "hostname": self.hostname,
            "mac": self.mac,
            "vendor": self.vendor,
            "is_online": self.is_online,
            "open_ports": self.open_ports,
            "device_type": self.device_type,
            "response_time_ms": self.response_time_ms,
            "last_seen": self.last_seen.isoformat(),
        }


class NetworkScanner:
    """Scans local network for devices and services.

    Capabilities:
    - ARP scan for device discovery
    - Ping sweep for online detection
    - Port scanning for service detection
    - MAC address vendor lookup
    - Device type classification
    """

    COMMON_PORTS = {
        22: "SSH",
        80: "HTTP",
        443: "HTTPS",
        445: "SMB",
        3389: "RDP",
        8080: "HTTP-Alt",
        5353: "mDNS",
        139: "NetBIOS",
        21: "FTP",
        25: "SMTP",
        53: "DNS",
        110: "POP3",
        143: "IMAP",
        3306: "MySQL",
        5432: "PostgreSQL",
        6379: "Redis",
        8443: "HTTPS-Alt",
    }

    DEVICE_TYPE_KEYWORDS = {
        "router": ["router", "gateway", "linksys", "netgear", "asus", "tplink", "dlink"],
        "phone": ["iphone", "android", "samsung", "pixel", "oneplus", "xiaomi", "huawei"],
        "laptop": ["laptop", "macbook", "thinkpad", "dell", "hp", "lenovo"],
        "desktop": ["desktop", "optiplex", "imac", "mac-pro"],
        "printer": ["printer", "canon", "epson", "hp-printer", "brother"],
        "tv": ["smart-tv", "roku", "fire-tv", "chromecast", "apple-tv"],
        "iot": ["alexa", "google-home", "nest", "ring", "smart"],
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.devices: dict[str, NetworkDevice] = {}
        self._local_ip = ""
        self._local_subnet = ""
        self._scan_active = False
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the network scanner."""
        if self._initialized:
            return
        self._detect_local_network()
        self._initialized = True
        logger.info(f"Network Scanner initialized (subnet: {self._local_subnet})")

    def _detect_local_network(self) -> None:
        """Detect local IP and subnet."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            self._local_ip = s.getsockname()[0]
            s.close()

            parts = self._local_ip.split(".")
            self._local_subnet = f"{parts[0]}.{parts[1]}.{parts[2]}"
            logger.debug(f"Local network: {self._local_ip} / {self._local_subnet}.0/24")
        except Exception as e:
            logger.warning(f"Could not detect local network: {e}")
            self._local_ip = "127.0.0.1"
            self._local_subnet = "127.0.0.1"

    async def scan_network(
        self,
        subnet: Optional[str] = None,
        timeout: float = 2.0,
        max_concurrent: int = 50,
    ) -> list[NetworkDevice]:
        """Scan the local network for active devices."""
        target = subnet or self._local_subnet
        self._scan_active = True
        self.devices.clear()

        logger.info(f"Starting network scan on {target}.0/24...")

        sem = asyncio.Semaphore(max_concurrent)
        tasks = []

        for i in range(1, 255):
            ip = f"{target}.{i}"
            tasks.append(self._scan_host(ip, timeout, sem))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, NetworkDevice) and result.is_online:
                self.devices[result.ip] = result

        self._scan_active = False
        logger.info(f"Network scan complete: {len(self.devices)} devices found")
        return list(self.devices.values())

    async def _scan_host(
        self, ip: str, timeout: float, sem: asyncio.Semaphore
    ) -> Optional[NetworkDevice]:
        """Scan a single host for availability and open ports."""
        async with sem:
            device = NetworkDevice(ip=ip)
            start = time.time()

            try:
                # Ping using asyncio
                proc = await asyncio.create_subprocess_shell(
                    f"ping -n 1 -w {int(timeout * 1000)} {ip}",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout + 1)

                if proc.returncode != 0:
                    device.is_online = False
                    return device

                device.response_time_ms = round((time.time() - start) * 1000, 1)
                device.is_online = True

                # Resolve hostname
                try:
                    hostname = await asyncio.get_event_loop().run_in_executor(
                        None, socket.gethostbyaddr, ip
                    )
                    device.hostname = hostname[0]
                except (socket.herror, socket.gaierror):
                    device.hostname = ""

                # Quick port scan on common ports
                device.open_ports = await self._scan_ports(ip, timeout=1.0)

                # Classify device
                device.device_type = self._classify_device(device)

            except asyncio.TimeoutError:
                device.is_online = False
            except Exception as e:
                logger.debug(f"Error scanning {ip}: {e}")
                device.is_online = False

            return device

    async def _scan_ports(
        self, ip: str, ports: Optional[list[int]] = None, timeout: float = 0.5
    ) -> list[int]:
        """Scan common ports on a host."""
        target_ports = ports or list(self.COMMON_PORTS.keys())
        open_ports = []

        async def check_port(port: int) -> Optional[int]:
            try:
                _, writer = await asyncio.wait_for(
                    asyncio.open_connection(ip, port),
                    timeout=timeout,
                )
                writer.close()
                await writer.wait_closed()
                return port
            except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
                return None

        sem = asyncio.Semaphore(20)
        async def limited_check(port):
            async with sem:
                return await check_port(port)

        tasks = [limited_check(p) for p in target_ports]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for r in results:
            if isinstance(r, int):
                open_ports.append(r)

        return sorted(open_ports)

    def _classify_device(self, device: NetworkDevice) -> str:
        """Classify device type based on hostname and ports."""
        name = (device.hostname + " " + device.vendor).lower()

        for dtype, keywords in self.DEVICE_TYPE_KEYWORDS.items():
            for kw in keywords:
                if kw in name:
                    return dtype

        # Port-based heuristics
        ports = set(device.open_ports)
        if 80 in ports or 443 in ports:
            return "server"
        if 3389 in ports:
            return "windows-pc"
        if 22 in ports:
            return "linux-device"
        if 445 in ports or 139 in ports:
            return "windows-pc"

        return "device"

    async def get_device_details(self, ip: str) -> Optional[NetworkDevice]:
        """Get detailed information about a specific device."""
        if ip in self.devices:
            device = self.devices[ip]
            # Refresh port scan
            device.open_ports = await self._scan_ports(ip)
            return device
        return None

    async def get_local_info(self) -> dict:
        """Get local network interface information."""
        info = {
            "local_ip": self._local_ip,
            "subnet": self._local_subnet,
            "gateway": await self._get_gateway(),
            "dns": await self._get_dns(),
            "interfaces": await self._get_interfaces(),
        }
        return info

    async def _get_gateway(self) -> str:
        """Get default gateway."""
        try:
            proc = await asyncio.create_subprocess_shell(
                "ipconfig | findstr /i 'Default Gateway'",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")
            for line in output.split("\n"):
                if ":" in line:
                    gw = line.split(":")[-1].strip()
                    if gw and gw != "":
                        return gw
        except Exception:
            pass
        return ""

    async def _get_dns(self) -> list[str]:
        """Get DNS servers."""
        try:
            proc = await asyncio.create_subprocess_shell(
                "ipconfig | findstr /i 'DNS Servers'",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode(errors="replace")
            dns_servers = []
            for line in output.split("\n"):
                if "DNS" in line and ":" in line:
                    dns = line.split(":")[-1].strip()
                    if dns:
                        dns_servers.append(dns)
            return dns_servers
        except Exception:
            return []

    async def _get_interfaces(self) -> list[dict]:
        """Get network interface details."""
        interfaces = []
        try:
            import psutil
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            io = psutil.net_io_counters(pernic=True)

            for name, addr_list in addrs.items():
                iface = {"name": name, "addresses": [], "is_up": False, "speed_mbps": 0}
                if name in stats:
                    iface["is_up"] = stats[name].isup
                    iface["speed_mbps"] = stats[name].speed
                if name in io:
                    iface["bytes_sent"] = io[name].bytes_sent
                    iface["bytes_recv"] = io[name].bytes_recv
                for addr in addr_list:
                    iface["addresses"].append({
                        "family": str(addr.family),
                        "address": addr.address,
                        "netmask": addr.netmask,
                    })
                interfaces.append(iface)
        except ImportError:
            logger.debug("psutil not available for interface details")
        return interfaces

    def get_status(self) -> dict:
        """Get scanner status."""
        return {
            "local_ip": self._local_ip,
            "subnet": self._local_subnet,
            "devices_found": len(self.devices),
            "scanning": self._scan_active,
            "initialized": self._initialized,
        }
