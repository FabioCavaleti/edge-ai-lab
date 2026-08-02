"""Benchmark the GPU MatMul operation behind the /gpu endpoint.

Runs the same GpuChecker code path the service uses, so native and container
results stay comparable: same model, same ORT build, same input shape. Writes
one JSON report per run; scripts/summarize.py aggregates those files into a
CSV plus a markdown summary table.

Must run as a module from the app directory so `services` resolves:

    uv run python -m scripts.benchmark --env native --power-mode 25W \\
        --revision $(git rev-parse --short HEAD)

--power-mode is not auto-detected: nvpmodel is a host-only binary, not
present inside the container, so the script can't query it reliably in both
environments. The Makefile queries it once (it always runs on the host,
whether launching a native run or a `docker run`) and passes the same value
to both targets - see `POWER_MODE` in docker-gpu/Makefile.
"""

import argparse
import json
import platform
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import onnxruntime as ort
from services import system
from services.gpu import GpuChecker, GpuNotAvailable

DEVICE_MODEL_PATH = "/proc/device-tree/model"
L4T_RELEASE_PATH = "/etc/nv_tegra_release"

# "# R39 (release), REVISION: 2.0, GCID: ..." -> "R39.2.0"
L4T_RELEASE_PATTERN = re.compile(r"(R\d+)\s*\(release\),\s*REVISION:\s*([\d.]+)")


def detect_device() -> str | None:
    """Return the board model, or None when it cannot be read.

    /proc/device-tree is not exposed inside the container, so container runs
    are expected to record None here.
    """
    try:
        # device-tree strings are NUL-terminated.
        return Path(DEVICE_MODEL_PATH).read_text().strip().rstrip("\x00")
    except OSError:
        return None


def detect_l4t_version() -> str | None:
    """Return the L4T version (e.g. "R39.2.0"), or None when it cannot be read.

    Readable both natively and inside the container.
    """
    try:
        content = Path(L4T_RELEASE_PATH).read_text()
    except OSError:
        return None

    match = L4T_RELEASE_PATTERN.search(content)
    return f"{match.group(1)}.{match.group(2)}" if match else None


class TelemetrySampler:
    """Sample device temperature and RAM on a background thread.

    Replaces the external `tegrastats` capture the Makefile used to wrap around
    each run. Same numbers, but recorded inside the run's own JSON, so a report
    can never be paired with the wrong trace - which is exactly what went wrong
    when two same-day runs appended to one log file.

    Reads three small sysfs/procfs files per tick, and ORT releases the GIL
    inside session.run(), so this does not distort the measured loop.
    """

    def __init__(self, interval_s: float = 0.25):
        self.interval_s = interval_s
        self._samples: list[dict[str, float | None]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _sample(self) -> dict[str, float | None]:
        ram_total_mb, ram_used_mb = system.read_meminfo()
        return {
            **system.read_thermal_zones(),  # default zones - same set /system exposes
            "ram_used_mb": float(ram_used_mb),
            "ram_total_mb": float(ram_total_mb),
        }

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._samples.append(self._sample())
            self._stop.wait(self.interval_s)

    def __enter__(self) -> "TelemetrySampler":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def summary(self) -> dict:
        """Peak temperatures and peak RAM over the sampled window."""
        if not self._samples:
            return {"samples": 0}

        def peak(key: str) -> float | None:
            values = [s[key] for s in self._samples if s[key] is not None]
            return max(values) if values else None

        return {
            "samples": len(self._samples),
            "interval_s": self.interval_s,
            "cpu_temp_peak_c": peak("cpu-thermal"),
            "gpu_temp_peak_c": peak("gpu-thermal"),
            "tj_temp_peak_c": peak("tj-thermal"),
            "ram_used_peak_mb": peak("ram_used_mb"),
            "ram_total_mb": self._samples[0]["ram_total_mb"],
        }


def run_benchmark(
    checker: GpuChecker, warmup: int, iterations: int
) -> tuple[list[float], float]:
    """Time `iterations` operations after discarding `warmup` of them.

    Returns per-operation latencies in milliseconds plus the wall-clock
    seconds the measured loop took. Wall time is measured here rather than
    summed from the latencies: GpuChecker.check() times only session.run(),
    so the sum would exclude loop overhead and overstate real throughput.
    """
    for _ in range(warmup):
        checker.check()

    latencies_ms: list[float] = []
    start = time.perf_counter()
    for _ in range(iterations):
        latencies_ms.append(checker.check()["op_latency_ms"])
    elapsed_s = time.perf_counter() - start

    return latencies_ms, elapsed_s


def compute_latency_stats(latencies_ms: list[float]) -> dict:
    """Summarize the latency distribution, in milliseconds.

    On p99: at the default 100 iterations numpy interpolates between the two
    slowest samples, so p99 is effectively the worst observation and moves
    with a single outlier. Use --iterations 1000 before treating p99 as a
    meaningful tail figure.
    """
    return {
        "p50": float(np.percentile(latencies_ms, 50)),
        "p95": float(np.percentile(latencies_ms, 95)),
        "p99": float(np.percentile(latencies_ms, 99)),
        "mean": float(np.mean(latencies_ms)),
        "min": float(np.min(latencies_ms)),
        "max": float(np.max(latencies_ms)),
    }


def compute_throughput(iterations: int, elapsed_s: float) -> float:
    """Operations completed per second of wall-clock time."""
    return iterations / elapsed_s


def build_report(
    args: argparse.Namespace,
    started_at: datetime,
    run_id: str,
    latency_stats: dict,
    throughput: float,
    telemetry_summary: dict,
) -> dict:
    """Assemble the JSON report: run metadata plus measurements.

    latency_stats/throughput must still be full precision here - rounding
    happens later, in round_for_output, never before or during computation.
    """
    return {
        "meta": {
            "env": args.env,
            "device": detect_device(),
            "l4t_version": detect_l4t_version(),
            "image_tag": args.image_tag,
            "image_id": args.image_id,
            "ort_version": ort.__version__,
            "python_version": platform.python_version(),
            "power_mode": args.power_mode,
            "warmup_iterations": args.warmup,
            "measured_iterations": args.iterations,
            "revision": args.revision,
            "started_at": started_at.isoformat(),
            "run_id": run_id,
        },
        "latency_ms": latency_stats,
        "throughput_ops_per_sec": throughput,
        "telemetry": telemetry_summary,
    }


def round_for_output(report: dict, ndigits: int = 3) -> dict:
    """Round float fields for the saved/printed report only.

    Never applied before or during compute_latency_stats/compute_throughput -
    only here, once, right before the report is shown or written, so nothing
    downstream (this run's own numbers, or future analysis reading the raw
    JSON files) ever computes from an already-rounded value.
    """
    return {
        **report,
        "latency_ms": {k: round(v, ndigits) for k, v in report["latency_ms"].items()},
        "throughput_ops_per_sec": round(report["throughput_ops_per_sec"], ndigits),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark the /gpu MatMul operation.")
    parser.add_argument(
        "--env",
        choices=["native", "container"],
        required=True,
        help="Where this run executes. Stated explicitly rather than detected, "
        "so the label always matches how the run was invoked.",
    )
    parser.add_argument(
        "--power-mode",
        choices=["15W", "25W", "MAXN_SUPER"],
        required=True,
        help="Active nvpmodel preset. The Makefile queries `nvpmodel -q` on "
        "the host and passes it here - this flag only records which mode "
        "was in effect, it does not change it.",
    )
    parser.add_argument("--warmup", type=int, default=100)
    parser.add_argument("--iterations", type=int, default=10000)
    parser.add_argument(
        "--revision",
        required=True,
        help="Code revision, e.g. $(git rev-parse --short HEAD). Passed in "
        "because .git is excluded from the Docker build context.",
    )
    parser.add_argument(
        "--image-tag",
        help="Image this container run came from. Passed in because a "
        "container cannot inspect its own tag.",
    )
    parser.add_argument(
        "--image-id",
        help="Image digest for container runs. Passed in because a container "
        "cannot inspect its own image; a local build has no RepoDigest, so "
        "this is the .Id from `docker image inspect`.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results"),
        help="Directory for the JSON report; created if missing. Inside the "
        "container, point this at a bind-mounted path.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    started_at = datetime.now(timezone.utc)
    run_id = f"{started_at.strftime('%Y%m%dT%H%M%SZ')}-{args.env}-{args.power_mode}"

    try:
        checker = GpuChecker()
    except GpuNotAvailable as e:
        raise SystemExit(f"benchmark aborted: {e}")

    with TelemetrySampler() as telemetry:
        try:
            latencies_ms, elapsed_s = run_benchmark(checker, args.warmup, args.iterations)
        finally:
            checker.close()

    report = build_report(
        args,
        started_at,
        run_id,
        compute_latency_stats(latencies_ms),
        compute_throughput(args.iterations, elapsed_s),
        telemetry.summary(),
    )
    report = round_for_output(report)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output_path = args.output_dir / f"{run_id}.json"
    output_path.write_text(json.dumps(report, indent=2) + "\n")

    print(json.dumps(report, indent=2))
    print(f"\nwrote {output_path}")


if __name__ == "__main__":
    main()
