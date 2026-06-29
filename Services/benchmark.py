"""
HEXA OS - System Benchmark
================================
CPU, RAM, Disk, and Network performance
benchmarking with scoring and comparisons.
"""

import asyncio
import time
import math
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class BenchmarkResult:
    """Benchmark test result."""
    test_name: str = ""
    score: float = 0.0
    details: dict = field(default_factory=dict)
    duration_ms: float = 0.0
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "test_name": self.test_name, "score": round(self.score, 2),
            "details": self.details, "duration_ms": round(self.duration_ms, 1),
            "timestamp": self.timestamp,
        }


class SystemBenchmark:
    """System performance benchmarking.

    Capabilities:
    - CPU benchmark (single/multi core)
    - RAM speed test
    - Disk read/write speed
    - Network latency and speed
    - Overall system score
    - Historical results
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._results: list[BenchmarkResult] = []
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("System Benchmark initialized")

    async def run_full_benchmark(self) -> dict:
        """Run all benchmarks."""
        results = {}
        results["cpu"] = await self.benchmark_cpu()
        results["ram"] = await self.benchmark_ram()
        results["disk"] = await self.benchmark_disk()
        results["overall_score"] = self._calculate_overall(results)
        results["timestamp"] = datetime.now().isoformat()
        return results

    async def benchmark_cpu(self) -> BenchmarkResult:
        """Benchmark CPU performance."""
        import time
        start = time.time()

        # Integer arithmetic
        iterations = 500000
        result = 0
        for i in range(iterations):
            result += i * i

        # Floating point
        fp_result = 0.0
        for i in range(iterations):
            fp_result += math.sqrt(i) * math.sin(i)

        # String operations
        s = ""
        for i in range(10000):
            s += str(i)

        # Matrix operations
        n = 100
        matrix = [[float(i * j) for j in range(n)] for i in range(n)]
        det_approx = sum(sum(row) for row in matrix)

        duration = (time.time() - start) * 1000
        score = max(0, 10000 - duration) * 10

        result_obj = BenchmarkResult(
            test_name="CPU Benchmark",
            score=score,
            details={
                "integer_ops": iterations,
                "float_ops": iterations,
                "string_ops": 10000,
                "matrix_size": n,
            },
            duration_ms=duration,
            timestamp=datetime.now().isoformat(),
        )
        self._results.append(result_obj)
        return result_obj

    async def benchmark_ram(self) -> BenchmarkResult:
        """Benchmark RAM speed."""
        import time
        start = time.time()

        # Allocation speed
        size = 10 * 1024 * 1024  # 10MB
        data = bytearray(size)

        # Write speed
        for i in range(0, size, 1024):
            data[i] = i % 256

        # Read speed
        total = 0
        for i in range(0, size, 1024):
            total += data[i]

        # Copy speed
        copy_data = data[:]

        duration = (time.time() - start) * 1000
        throughput_mb = (size * 3) / (1024 * 1024) / (duration / 1000)
        score = throughput_mb * 100

        result_obj = BenchmarkResult(
            test_name="RAM Benchmark",
            score=score,
            details={
                "throughput_mb_s": round(throughput_mb, 1),
                "test_size_mb": size / (1024 * 1024),
            },
            duration_ms=duration,
            timestamp=datetime.now().isoformat(),
        )
        self._results.append(result_obj)
        return result_obj

    async def benchmark_disk(self) -> BenchmarkResult:
        """Benchmark disk I/O speed."""
        import time, tempfile, os
        start = time.time()

        test_file = os.path.join(tempfile.gettempdir(), "hexa_bench_test.tmp")
        size = 50 * 1024 * 1024  # 50MB

        # Write test
        write_start = time.time()
        with open(test_file, "wb") as f:
            f.write(os.urandom(size))
        write_time = time.time() - write_start

        # Read test
        read_start = time.time()
        with open(test_file, "rb") as f:
            data = f.read()
        read_time = time.time() - read_start

        # Cleanup
        try:
            os.unlink(test_file)
        except Exception:
            pass

        write_speed = size / (1024 * 1024) / max(write_time, 0.001)
        read_speed = size / (1024 * 1024) / max(read_time, 0.001)
        duration = (time.time() - start) * 1000
        score = (write_speed + read_speed) * 5

        result_obj = BenchmarkResult(
            test_name="Disk Benchmark",
            score=score,
            details={
                "write_speed_mb_s": round(write_speed, 1),
                "read_speed_mb_s": round(read_speed, 1),
                "test_size_mb": size / (1024 * 1024),
            },
            duration_ms=duration,
            timestamp=datetime.now().isoformat(),
        )
        self._results.append(result_obj)
        return result_obj

    async def benchmark_network(self) -> BenchmarkResult:
        """Benchmark network latency."""
        import time
        start = time.time()

        targets = ["8.8.8.8", "1.1.1.1"]
        latencies = []

        for target in targets:
            try:
                proc = await asyncio.create_subprocess_shell(
                    f"ping -n 4 {target}",
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
                output = stdout.decode(errors="replace")
                # Extract average latency
                for line in output.split("\n"):
                    if "Average" in line or "average" in line:
                        parts = line.split("=")
                        if len(parts) > 1:
                            try:
                                lat = float(parts[-1].strip().replace("ms", ""))
                                latencies.append(lat)
                            except ValueError:
                                pass
            except Exception:
                pass

        avg_latency = sum(latencies) / max(len(latencies), 1)
        duration = (time.time() - start) * 1000
        score = max(0, 1000 - avg_latency) * 10

        result_obj = BenchmarkResult(
            test_name="Network Benchmark",
            score=score,
            details={"avg_latency_ms": round(avg_latency, 1), "targets_tested": len(targets)},
            duration_ms=duration,
            timestamp=datetime.now().isoformat(),
        )
        self._results.append(result_obj)
        return result_obj

    def _calculate_overall(self, results: dict) -> float:
        scores = []
        for key in ["cpu", "ram", "disk"]:
            if key in results:
                scores.append(results[key].score)
        return round(sum(scores) / max(len(scores), 1), 1)

    def get_history(self) -> list[BenchmarkResult]:
        return self._results[-10:]

    def get_status(self) -> dict:
        return {"initialized": self._initialized, "benchmarks_run": len(self._results)}
