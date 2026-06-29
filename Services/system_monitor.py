"""
HEXA OS - System Monitor
============================
Continuous monitoring of CPU, GPU, RAM, disk, battery,
temperature, network, and running processes.
"""

import asyncio
import time
from typing import Optional, Callable
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class HardwareMetrics:
    """Current hardware metrics snapshot."""
    timestamp: datetime = field(default_factory=datetime.now)
    cpu_percent: float = 0.0
    cpu_count: int = 0
    cpu_freq_mhz: float = 0.0
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    ram_available_gb: float = 0.0
    swap_percent: float = 0.0
    disk_read_mb: float = 0.0
    disk_write_mb: float = 0.0
    disk_percent: float = 0.0
    disk_used_gb: float = 0.0
    disk_total_gb: float = 0.0
    gpu_percent: float = 0.0
    gpu_memory_percent: float = 0.0
    gpu_temperature: Optional[float] = None
    gpu_power_w: Optional[float] = None
    battery_percent: Optional[float] = None
    battery_charging: bool = False
    battery_time_left: Optional[float] = None
    temperature_cpu: Optional[float] = None
    network_sent_mb: float = 0.0
    network_recv_mb: float = 0.0
    network_connections: int = 0
    top_processes: list[dict] = field(default_factory=list)
    alerts: list[dict] = field(default_factory=list)


@dataclass
class ProcessInfo:
    """Information about a running process."""
    pid: int
    name: str
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    threads: int = 0
    status: str = ""
    started: Optional[datetime] = None


class SystemMonitor:
    """Continuous system resource monitoring.

    Tracks:
    - CPU usage, frequency, temperature
    - RAM and swap usage
    - Disk I/O and usage
    - GPU utilization and memory
    - Battery status
    - Network traffic
    - Top processes by resource usage
    - Resource alerts and thresholds
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.metrics = HardwareMetrics()
        self._history: list[HardwareMetrics] = []
        self._max_history = 1000
        self._monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None
        self._alert_callbacks: list[Callable] = []
        self._thresholds = {
            "cpu_percent": 85.0,
            "ram_percent": 80.0,
            "disk_percent": 90.0,
            "battery_percent": 20.0,
            "gpu_percent": 95.0,
            "temperature_cpu": 80.0,
        }
        self._initialized = False
        self._prev_disk_io = None
        self._prev_net_io = None
        self._prev_time = None

    async def initialize(self) -> None:
        """Initialize the system monitor."""
        if self._initialized:
            return

        if self.config:
            mon = self.config.monitoring
            self._thresholds.update({
                "cpu_percent": mon.cpu_alert_threshold,
                "ram_percent": mon.ram_alert_threshold,
                "disk_percent": mon.disk_alert_threshold,
                "battery_percent": mon.battery_alert_threshold,
                "temperature_cpu": mon.temperature_alert_threshold,
            })

        self._initialized = True
        logger.info("System Monitor initialized")

    async def start(self, interval_seconds: int = 5) -> None:
        """Start continuous monitoring."""
        if self._monitoring:
            return

        self._monitoring = True
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval_seconds))
        logger.info(f"System monitoring started (interval={interval_seconds}s)")

    async def stop(self) -> None:
        """Stop monitoring."""
        self._monitoring = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        logger.info("System monitoring stopped")

    async def _monitor_loop(self, interval_seconds: int) -> None:
        """Main monitoring loop."""
        while self._monitoring:
            try:
                await self._collect_metrics()
                self._check_alerts()
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitor error: {e}")
                await asyncio.sleep(interval_seconds)

    async def _collect_metrics(self) -> None:
        """Collect all hardware metrics."""
        try:
            import psutil

            self.metrics.timestamp = datetime.now()

            # CPU
            self.metrics.cpu_percent = psutil.cpu_percent(interval=0.1)
            self.metrics.cpu_count = psutil.cpu_count()
            freq = psutil.cpu_freq()
            if freq:
                self.metrics.cpu_freq_mhz = freq.current

            # RAM
            ram = psutil.virtual_memory()
            self.metrics.ram_percent = ram.percent
            self.metrics.ram_used_gb = round(ram.used / (1024**3), 2)
            self.metrics.ram_total_gb = round(ram.total / (1024**3), 2)
            self.metrics.ram_available_gb = round(ram.available / (1024**3), 2)

            # Swap
            swap = psutil.swap_memory()
            self.metrics.swap_percent = swap.percent

            # Disk I/O
            disk_io = psutil.disk_io_counters()
            now = time.time()
            if self._prev_disk_io and self._prev_time:
                dt = now - self._prev_time
                self.metrics.disk_read_mb = round(
                    (disk_io.read_bytes - self._prev_disk_io.read_bytes) / (1024**2) / max(dt, 0.001), 2
                )
                self.metrics.disk_write_mb = round(
                    (disk_io.write_bytes - self._prev_disk_io.write_bytes) / (1024**2) / max(dt, 0.001), 2
                )
            self._prev_disk_io = disk_io

            # Disk usage
            disk = psutil.disk_usage("/")
            self.metrics.disk_percent = disk.percent
            self.metrics.disk_used_gb = round(disk.used / (1024**3), 2)
            self.metrics.disk_total_gb = round(disk.total / (1024**3), 2)

            # Network
            net_io = psutil.net_io_counters()
            if self._prev_net_io:
                self.metrics.network_sent_mb = round(
                    (net_io.bytes_sent - self._prev_net_io.bytes_sent) / (1024**2), 2
                )
                self.metrics.network_recv_mb = round(
                    (net_io.bytes_recv - self._prev_net_io.bytes_recv) / (1024**2), 2
                )
            self._prev_net_io = net_io
            self._prev_time = now

            self.metrics.network_connections = len(psutil.net_connections())

            # Battery
            battery = psutil.sensors_battery()
            if battery:
                self.metrics.battery_percent = battery.percent
                self.metrics.battery_charging = battery.power_plugged

            # GPU (best effort)
            await self._collect_gpu_metrics()

            # Top processes
            await self._collect_top_processes()

            # Store in history
            self._history.append(self.metrics)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history // 2:]

        except ImportError:
            logger.debug("psutil not available")
        except Exception as e:
            logger.error(f"Metrics collection error: {e}")

    async def _collect_gpu_metrics(self) -> None:
        """Collect GPU metrics."""
        try:
            import GPUtil
            gpus = GPUtil.getGPUs()
            if gpus:
                gpu = gpus[0]
                self.metrics.gpu_percent = gpu.load * 100
                self.metrics.gpu_memory_percent = gpu.memoryUtil * 100
                self.metrics.gpu_temperature = gpu.temperature
        except Exception:
            pass

    async def _collect_top_processes(self) -> None:
        """Get top processes by resource usage."""
        try:
            import psutil

            processes = []
            for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "status"]):
                try:
                    info = proc.info
                    mem_mb = 0
                    if info.get("memory_info"):
                        mem_mb = info["memory_info"].rss / (1024 * 1024)

                    processes.append({
                        "pid": info["pid"],
                        "name": info.get("name", ""),
                        "cpu_percent": info.get("cpu_percent", 0) or 0,
                        "memory_mb": round(mem_mb, 1),
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            processes.sort(key=lambda p: p["memory_mb"], reverse=True)
            self.metrics.top_processes = processes[:10]

        except Exception as e:
            logger.warning(f"Process collection error: {e}")

    def _check_alerts(self) -> None:
        """Check metrics against thresholds and generate alerts."""
        alerts = []

        if self.metrics.cpu_percent > self._thresholds["cpu_percent"]:
            alerts.append({
                "type": "cpu",
                "severity": "critical" if self.metrics.cpu_percent > 95 else "warning",
                "message": f"CPU usage at {self.metrics.cpu_percent:.1f}%",
                "value": self.metrics.cpu_percent,
                "threshold": self._thresholds["cpu_percent"],
            })

        if self.metrics.ram_percent > self._thresholds["ram_percent"]:
            alerts.append({
                "type": "ram",
                "severity": "critical" if self.metrics.ram_percent > 95 else "warning",
                "message": f"RAM usage at {self.metrics.ram_percent:.1f}%",
                "value": self.metrics.ram_percent,
                "threshold": self._thresholds["ram_percent"],
            })

        if self.metrics.disk_percent > self._thresholds["disk_percent"]:
            alerts.append({
                "type": "disk",
                "severity": "critical" if self.metrics.disk_percent > 95 else "warning",
                "message": f"Disk usage at {self.metrics.disk_percent:.1f}%",
                "value": self.metrics.disk_percent,
                "threshold": self._thresholds["disk_percent"],
            })

        if (self.metrics.battery_percent is not None and
                self.metrics.battery_percent < self._thresholds["battery_percent"] and
                not self.metrics.battery_charging):
            alerts.append({
                "type": "battery",
                "severity": "critical",
                "message": f"Battery at {self.metrics.battery_percent:.0f}%",
                "value": self.metrics.battery_percent,
                "threshold": self._thresholds["battery_percent"],
            })

        self.metrics.alerts = alerts

        # Notify callbacks
        for alert in alerts:
            for callback in self._alert_callbacks:
                try:
                    callback(alert)
                except Exception:
                    pass

    def on_alert(self, callback: Callable) -> None:
        """Register an alert callback."""
        self._alert_callbacks.append(callback)

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def get_current_metrics(self) -> dict:
        """Get current system metrics."""
        return {
            "timestamp": self.metrics.timestamp.isoformat(),
            "cpu": {
                "percent": self.metrics.cpu_percent,
                "count": self.metrics.cpu_count,
                "freq_mhz": self.metrics.cpu_freq_mhz,
            },
            "ram": {
                "percent": self.metrics.ram_percent,
                "used_gb": self.metrics.ram_used_gb,
                "total_gb": self.metrics.ram_total_gb,
                "available_gb": self.metrics.ram_available_gb,
            },
            "swap_percent": self.metrics.swap_percent,
            "disk": {
                "percent": self.metrics.disk_percent,
                "used_gb": self.metrics.disk_used_gb,
                "total_gb": self.metrics.disk_total_gb,
                "read_mb_s": self.metrics.disk_read_mb,
                "write_mb_s": self.metrics.disk_write_mb,
            },
            "gpu": {
                "percent": self.metrics.gpu_percent,
                "memory_percent": self.metrics.gpu_memory_percent,
                "temperature": self.metrics.gpu_temperature,
            },
            "battery": {
                "percent": self.metrics.battery_percent,
                "charging": self.metrics.battery_charging,
            },
            "network": {
                "sent_mb": self.metrics.network_sent_mb,
                "recv_mb": self.metrics.network_recv_mb,
                "connections": self.metrics.network_connections,
            },
            "top_processes": self.metrics.top_processes,
            "alerts": self.metrics.alerts,
        }

    def get_health_summary(self) -> str:
        """Get a human-readable health summary."""
        status_parts = []

        if self.metrics.cpu_percent > 80:
            status_parts.append(f"CPU high ({self.metrics.cpu_percent:.0f}%)")
        if self.metrics.ram_percent > 80:
            status_parts.append(f"RAM high ({self.metrics.ram_percent:.0f}%)")
        if self.metrics.disk_percent > 85:
            status_parts.append(f"Disk low ({self.metrics.disk_percent:.0f}% used)")
        if self.metrics.battery_percent and self.metrics.battery_percent < 20:
            status_parts.append(f"Battery critical ({self.metrics.battery_percent:.0f}%)")

        if not status_parts:
            return "System healthy - all resources nominal"

        return "Issues: " + ", ".join(status_parts)

    def get_history(self, minutes: int = 60) -> list[dict]:
        """Get metric history for the specified time range."""
        cutoff = datetime.now().timestamp() - (minutes * 60)
        return [
            {
                "timestamp": m.timestamp.isoformat(),
                "cpu": m.cpu_percent,
                "ram": m.ram_percent,
                "disk": m.disk_percent,
            }
            for m in self._history
            if m.timestamp.timestamp() > cutoff
        ]
