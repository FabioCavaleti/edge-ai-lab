"""Aggregate benchmark JSON reports into one CSV plus a markdown summary table.

Deliberately outside app/ (which is its own standalone uv project, kept
self-contained for the Docker build context) - this needs pandas, which lives
in the root Jupyter/analysis environment instead.

Run from the repository root:

    uv run python docker-gpu/scripts/summarize.py

One directory in, one CSV out. A second benchmark session goes in its own
directory and gets its own CSV, so two sessions are never blended:

    uv run python docker-gpu/scripts/summarize.py --raw-subdir raw-reversed
"""

import argparse
import json
from pathlib import Path

import pandas as pd

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"

# Renamed from the JSON's nested meta_*/latency_ms_*/telemetry_* dotted names
# (via json_normalize) to flat, readable CSV column names.
COLUMN_RENAME = {
    "meta_run_id": "run_id",
    "meta_started_at": "timestamp_utc",
    "meta_env": "env",
    "meta_power_mode": "power_mode",
    "meta_image_id": "image_id",
    "meta_device": "device",
    "meta_l4t_version": "l4t_version",
    "meta_ort_version": "ort_version",
    "meta_python_version": "python_version",
    "meta_warmup_iterations": "warmup_iterations",
    "meta_measured_iterations": "measured_iterations",
    "latency_ms_p50": "p50_ms",
    "latency_ms_p95": "p95_ms",
    "latency_ms_p99": "p99_ms",
    "latency_ms_mean": "mean_ms",
    "latency_ms_min": "min_ms",
    "latency_ms_max": "max_ms",
    "throughput_ops_per_sec": "throughput_ops_per_sec",
    "telemetry_cpu_temp_peak_c": "cpu_temp_peak_c",
    "telemetry_gpu_temp_peak_c": "gpu_temp_peak_c",
    "telemetry_tj_temp_peak_c": "tj_temp_peak_c",
    "telemetry_ram_used_peak_mb": "ram_used_peak_mb",
    "telemetry_ram_total_mb": "ram_total_mb",
}

CSV_COLUMNS = list(COLUMN_RENAME.values())


def load_reports(results_dir: Path) -> pd.DataFrame:
    reports = [json.loads(p.read_text()) for p in sorted(results_dir.glob("*.json"))]
    if not reports:
        raise SystemExit(f"no *.json reports found in {results_dir}")
    df = pd.json_normalize(reports, sep="_")
    return df.rename(columns=COLUMN_RENAME)[CSV_COLUMNS]


def build_summary_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (env, power_mode): n, median/spread of per-run p50, median
    throughput, and the worst tj seen across all runs in that condition.

    The min-max spread of per-run p50s is the point of the exercise - it is
    what lets a reader see whether the native/container gap is bigger than
    the noise between repeats, not a single-run coincidence.
    """
    grouped = df.groupby(["env", "power_mode"])
    summary = grouped.agg(
        n=("p50_ms", "count"),
        p50_median_ms=("p50_ms", "median"),
        p50_min_ms=("p50_ms", "min"),
        p50_max_ms=("p50_ms", "max"),
        throughput_median_ops_s=("throughput_ops_per_sec", "median"),
        tj_peak_c=("tj_temp_peak_c", "max"),
    ).reset_index()
    summary["p50_spread_ms"] = summary["p50_max_ms"] - summary["p50_min_ms"]
    return summary.round(3)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw-subdir",
        default="raw",
        help="Directory under results/ holding the JSON reports (default: raw). "
        "The CSV is named after it: raw -> summary.csv, "
        "raw-reversed -> summary-reversed.csv.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    df = load_reports(RESULTS_DIR / args.raw_subdir)

    stem = "summary" if args.raw_subdir == "raw" else args.raw_subdir.replace("raw", "summary")
    csv_path = RESULTS_DIR / f"{stem}.csv"
    df.to_csv(csv_path, index=False)
    print(f"wrote {csv_path} ({len(df)} rows)")

    summary = build_summary_table(df)
    print()
    print(summary.to_markdown(index=False))


if __name__ == "__main__":
    main()
