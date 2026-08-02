# Benchmark Results — Native vs. Container, Three Power Modes

Real measurements of the same GPU operation, the tiny MatMul behind `/gpu`, run natively and inside the `runtime` image at three `nvpmodel` power presets.

## Method

- Same model, same ONNX Runtime build, same input shape, same code path (`GpuChecker.check()`), whether the run is native or in the container. See [`../app/scripts/benchmark.py`](../app/scripts/benchmark.py).
- 100 warm-up iterations discarded, 10,000 measured per run.
- Native and container runs are **interleaved** within each power mode (`make bench-sweep`) rather than run as two separate blocks, so short-term drift hits both arms roughly equally instead of loading onto the native-vs-container comparison.
- **50 repetitions per condition**, for native and container at all three power modes (15W, 25W, MAXN_SUPER). 300 runs total.
- Power modes were run sequentially rather than randomized, because switching `nvpmodel` is a manual step. This session ran MAXN_SUPER first, then 15W, then 25W. See the run-order note below for why that matters.
- Telemetry (peak CPU, GPU and junction temperature, peak RAM) is sampled by the benchmark process itself, on a background thread, and written into the same JSON as the latencies it describes. Nothing has to be paired up afterwards.
- Each run gets a unique second-resolution ID, so same-day reruns can't collide.

Reproduction:

```bash
sudo nvpmodel -m <0|1|2>          # set the power mode first: 15W, 25W, MAXN_SUPER
nvpmodel -q                       # confirm it actually took effect
make bench-sweep BENCH_REPS=50    # interleaves native/container at the active mode
uv run python docker-gpu/scripts/summarize.py   # from the repo root, once all three modes are done
```

## Results

Aggregated per `(env, power_mode)`, n=50 each. Full per-run data is in [`summary.csv`](summary.csv), raw reports in [`raw/`](raw/):

| env       | power_mode | p50 median (ms) | p50 min–max (ms) | p95 median (ms) | throughput median (ops/s) | peak tj (°C) |
|-----------|------------|-----------------:|-------------------|-----------------:|---------------------------:|-------------:|
| native    | 15W        | 0.295            | 0.289–0.378       | 0.392             | 3006                       | 50.97        |
| container | 15W        | 0.292            | 0.288–0.359       | 0.578             | 2889                       | 50.97        |
| native    | 25W        | 0.338            | 0.334–0.343       | 0.654             | 2629                       | 50.91        |
| container | 25W        | 0.337            | 0.334–0.346       | 0.416             | 2747                       | 50.97        |
| native    | MAXN_SUPER | 0.284            | 0.252–0.366       | 0.592             | 2988                       | 50.59        |
| container | MAXN_SUPER | 0.264            | 0.252–0.347       | 0.458             | 3238                       | 50.59        |

## Interpretation

Conclusions only. The working behind them — the plots, the correlations, and the check against the device's own clock table — is in [`analysis.ipynb`](analysis.ipynb), which runs top to bottom from [`summary.csv`](summary.csv). If a claim here needs re-checking, that notebook is where to look.

Native vs. container: I can't find a container penalty in this data. Median-to-median differences are -0.85% at 15W, -0.30% at 25W, and -7.38% at MAXN_SUPER. The sign is negative in all three, meaning the container was nominally *faster* every time, which already argues against a containerization cost.

At 15W and 25W the gaps are tiny in absolute terms: 0.0025ms and 0.0010ms. MAXN_SUPER's 7.4% is larger and worth naming honestly, but it's still 0.021ms against a native run-to-run spread of 0.114ms at that mode. In every case the gap between environments is smaller than the spread between repeats inside a single environment. Whatever separates native from container here is below what this setup can resolve.

Power mode and latency don't move together the way the names suggest. By median p50, MAXN_SUPER is fastest at 0.269ms, 15W is next at 0.294ms, and 25W is the *slowest* at 0.338ms. A higher power budget does not buy lower latency in a straight line.

The explanation I trust is the clock table. Reading `/etc/nvpmodel.conf` and the live `cpufreq`/`devfreq` tables directly (see `../fundamentals.md`), 25W's CPU clock ceiling of 1.344 GHz is *lower* than 15W's 1.4976 GHz, even though 25W has the higher GPU ceiling (918 vs. 612 MHz) and memory ceiling (3199 vs. 2133 MHz). The modes don't scale every clock together.

For an operation this small, GPU compute time is plausibly sub-microsecond, and the measured ~0.3ms is dominated by CPU-side dispatch. If that's right, latency should scale roughly with the inverse of the CPU ceiling. It does:

| mode | CPU ceiling | predicted ratio vs MAXN | observed ratio | observed p50 |
|------|---:|---:|---:|---:|
| MAXN_SUPER | 1.728 GHz | 1.000 | 1.000 | 0.269 ms |
| 15W | 1.4976 GHz | 1.154 | 1.093 | 0.294 ms |
| 25W | 1.344 GHz | 1.286 | 1.257 | 0.338 ms |

The rank order matches exactly, and the magnitudes are close. That's a prediction the config table makes independently of the measurements, and the measurements agree with it. It still isn't proof: confirming it needs an actual CPU-vs-GPU time breakdown from a profiler, not a correlation against a config file. That's the next concrete step if I revisit this.

There's a catch. I ran the modes in the same order the clock-ceiling explanation predicts: MAXN_SUPER first, then 15W, then 25W, with no reboot between them. Median latency rose in exactly that order. A device that simply got slower as the session went on would produce the identical ranking, so this session on its own can't tell the two explanations apart.

What I can say is that the change is stepped, not continuous. Correlating run order against p50 *within* each block gives almost nothing (-0.05 at 15W, -0.09 at 25W, -0.11 at MAXN_SUPER), against +0.60 across the whole session. The session-level number is almost entirely the three plateau levels, with sharp steps at each `nvpmodel` switch, rather than a slope inside any one block. So there's no visible drift while a mode is held constant. That weakens the warm-up explanation without eliminating it. Randomizing or rotating mode order across repetitions, and rebooting between switches, is what would actually settle it.

Peak junction temperature tracks session time rather than power mode. Tj rose from ~48.2°C over the first ten runs to ~50.9°C over the last ten. Sorted by block, MAXN_SUPER is the *coolest* on average (49.83°C) and 25W the warmest (50.51°C). That's the reverse of what power draw alone would predict, and it matches the order they ran in. The device warmed up over the session and stayed warm. Combined with the flat within-block latency, thermal throttling doesn't look like the driver of the mode differences, but the same sequential-order limitation applies here as above.

Tail behavior differs more than medians do, and it doesn't favor one environment consistently. Counting runs with a spiky tail (p95 > 0.7ms) out of 50 per condition:

| power mode | native | container |
|---|---:|---:|
| 15W | 3 | 12 |
| 25W | 25 | 7 |
| MAXN_SUPER | 22 | 12 |

Throughput follows the same pattern, because it's measured over the whole 10,000-iteration wall-clock loop and so is sensitive to occasional slow operations in a way p50 isn't: container is ahead by 4.5% at 25W and 8.4% at MAXN_SUPER, but *behind* by 3.9% at 15W, the one mode where native had the cleaner tail.

So native ran spikier at the two higher power modes and container ran spikier at 15W. I don't have an explanation for either direction. No system-level metric I captured correlates with it, and chasing it further needs per-operation latencies rather than percentiles, or a profiler.

## Files in this directory

- `analysis.ipynb` — the investigation behind the conclusions above, organised around four questions: does the container cost anything, why is 25W slower than 15W, can I trust that given the run order, and what's happening in the tails. It runs top to bottom from `summary.csv` and holds every plot and correlation the section above leans on. New questions get worked out there; this README is where the answers get written up.
- `raw/<timestamp>-<env>-<power-mode>.json` — one report per run, with full metadata (device, L4T/JetPack, ORT version, image ID, run ID, timestamps), latency stats, throughput, and the in-process telemetry summary. They live in a subfolder so the individual run files don't bury this README and `summary.csv`.
- `summary.csv` — every run flattened to one row, generated by `scripts/summarize.py` from everything in `raw/`. At 300 runs a hand-maintained markdown table would stop being an honest summary of the underlying data.
