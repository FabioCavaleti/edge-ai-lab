# Benchmark Results — Native vs. Container, Three Power Modes

Real measurements of the same GPU operation, the tiny MatMul behind `/gpu`, run natively and inside the `runtime` image at three `nvpmodel` power presets.

Two sessions, 450 runs. The second one exists because the first had a confound I couldn't argue my way out of: I ran the power modes in the order the explanation predicts, so run order and power mode changed together. The second session runs the modes in reverse to break that.

## Method

- Same model, same ONNX Runtime build, same input shape, same code path (`GpuChecker.check()`), whether the run is native or in the container. See [`../app/scripts/benchmark.py`](../app/scripts/benchmark.py).
- 100 warm-up iterations discarded, 10,000 measured per run. Every number below is a summary of a summary.
- Native and container runs are **interleaved** within each power mode (`make bench-sweep`) rather than run as two separate blocks, so short-term drift hits both arms roughly equally instead of loading onto the native-vs-container comparison.
- Power modes run sequentially, not randomized, because switching `nvpmodel` is a manual step.

| session | date | reps per condition | runs | power-mode order | data |
|---------|------|-------------------:|-----:|------------------|------|
| first | 2026-08-02 | 50 | 300 | MAXN_SUPER → 15W → 25W | [`summary.csv`](summary.csv), [`raw/`](raw/) |
| reversed | 2026-08-03 | 25 | 150 | 25W → 15W → MAXN_SUPER | [`summary-reversed.csv`](summary-reversed.csv), [`raw-reversed/`](raw-reversed/) |

- Telemetry (peak CPU, GPU and junction temperature, peak RAM) is sampled by the benchmark process itself, on a background thread, and written into the same JSON as the latencies it describes. Nothing has to be paired up afterwards.
- Each run gets a unique second-resolution ID, so same-day reruns can't collide.

Reproduction:

```bash
sudo nvpmodel -m <0|1|2>          # set the power mode first: 15W, 25W, MAXN_SUPER
nvpmodel -q                       # confirm it actually took effect
make bench-sweep BENCH_REPS=50    # interleaves native/container at the active mode

# a second session goes in its own directory, so the two never blend
make bench-sweep BENCH_REPS=25 RAW_SUBDIR=raw-reversed

# from the repo root, once all three modes are done
uv run python docker-gpu/scripts/summarize.py
uv run python docker-gpu/scripts/summarize.py --raw-subdir raw-reversed
```

## Results

First session, aggregated per `(env, power_mode)`, n=50 each:

| env       | power_mode | p50 median (ms) | p50 min–max (ms) | p95 median (ms) | throughput median (ops/s) | peak tj (°C) |
|-----------|------------|-----------------:|-------------------|-----------------:|---------------------------:|-------------:|
| native    | 15W        | 0.295            | 0.289–0.378       | 0.392             | 3006                       | 50.97        |
| container | 15W        | 0.292            | 0.288–0.359       | 0.578             | 2889                       | 50.97        |
| native    | 25W        | 0.338            | 0.334–0.343       | 0.654             | 2629                       | 50.91        |
| container | 25W        | 0.337            | 0.334–0.346       | 0.416             | 2747                       | 50.97        |
| native    | MAXN_SUPER | 0.284            | 0.252–0.366       | 0.592             | 2988                       | 50.59        |
| container | MAXN_SUPER | 0.264            | 0.252–0.347       | 0.458             | 3238                       | 50.59        |

Reversed session, n=25 each:

| env       | power_mode | p50 median (ms) | p50 min–max (ms) | p95 median (ms) | throughput median (ops/s) | peak tj (°C) |
|-----------|------------|-----------------:|-------------------|-----------------:|---------------------------:|-------------:|
| native    | 15W        | 0.295            | 0.289–0.365       | 0.417             | 2967                       | 49.03        |
| container | 15W        | 0.291            | 0.288–0.339       | 0.583             | 2872                       | 48.91        |
| native    | 25W        | 0.338            | 0.336–0.345       | 0.954             | 2578                       | 48.38        |
| container | 25W        | 0.336            | 0.334–0.341       | 0.393             | 2823                       | 48.41        |
| native    | MAXN_SUPER | 0.258            | 0.254–0.339       | 0.507             | 3057                       | 49.47        |
| container | MAXN_SUPER | 0.259            | 0.252–0.336       | 0.383             | 3231                       | 49.50        |

## Interpretation

Conclusions only. The plots, the correlations and the check against the device's own clock table are in [`analysis.ipynb`](analysis.ipynb), which runs top to bottom from both CSVs. If a claim here needs re-checking, that notebook is where to look.

### No container penalty I can measure

Median-to-median differences, container against native:

| power mode | first session | reversed session |
|---|---:|---:|
| 15W | -0.85% | -1.36% |
| 25W | -0.30% | -0.59% |
| MAXN_SUPER | -7.38% | **+0.39%** |

Two things make this a real answer rather than just small numbers. Every gap is smaller than the run-to-run spread *within* a single environment: at MAXN_SUPER in the first session, 0.021ms of gap against 0.114ms of native spread. And the sign doesn't hold across sessions, which is what noise looks like and not what an overhead looks like.

The -7.38% is the interesting one, because it didn't replicate. It came back as +0.39%, and the reason is in the bimodality section below: it was never an environment effect.

### Power mode and latency don't move together the way the names suggest

By median p50, MAXN_SUPER is fastest at 0.269ms, 15W is next at 0.294ms, and 25W is the *slowest* at 0.338ms. A higher power budget does not buy lower latency in a straight line.

The explanation I trust is the clock table. Reading `/etc/nvpmodel.conf` and the live `cpufreq`/`devfreq` tables directly (see `../fundamentals.md`), 25W's CPU clock ceiling of 1.344 GHz is *lower* than 15W's 1.4976 GHz, even though 25W has the higher GPU ceiling (918 vs. 612 MHz) and memory ceiling (3199 vs. 2133 MHz). The modes don't scale every clock together.

For an operation this small, GPU compute time is plausibly sub-microsecond, and the measured ~0.3ms is dominated by CPU-side dispatch. If that's right, latency should scale roughly with the inverse of the CPU ceiling. It does:

| mode | CPU ceiling | predicted ratio vs MAXN | observed ratio | observed p50 |
|------|---:|---:|---:|---:|
| MAXN_SUPER | 1.728 GHz | 1.000 | 1.000 | 0.269 ms |
| 15W | 1.4976 GHz | 1.154 | 1.093 | 0.294 ms |
| 25W | 1.344 GHz | 1.286 | 1.257 | 0.338 ms |

The rank order matches exactly, and the magnitudes are close. That's a prediction the config table makes independently of the measurements, and the measurements agree with it. It still isn't proof: confirming it needs an actual CPU-vs-GPU time breakdown from a profiler, not a correlation against a config file. That's the next concrete step if I revisit this.

### Run order is not the explanation, and that took an experiment to establish

The first session had a genuine confound. I ran the modes in the same order the clock-ceiling explanation predicts (MAXN_SUPER, then 15W, then 25W, with no reboot between them), and latency rose in exactly that order. A device that simply got slower over an afternoon produces the identical ranking. That session could not tell the two apart.

Three things settle it now.

Latency is flat inside each block. Correlating run order against p50 *within* a block gives almost nothing (-0.05 at 15W, -0.09 at 25W, -0.11 at MAXN_SUPER), against +0.60 across the whole session. The session-level figure is the three plateau levels with sharp steps at each `nvpmodel` switch, not a slope inside any block.

Temperature rises and latency doesn't follow. Inside a block, peak junction temperature tracks elapsed time almost perfectly (r = 0.84 to 0.96, climbing 1.3–2.4°C) while having no relationship to latency (r = -0.03 to -0.12). The obvious time-varying mechanism is measured, strongly present, and does not predict speed.

The reversed session settles it. Running the modes in the opposite order flipped the session-level correlation from **+0.60 to -0.64**: latency fell as the session went on, which is what the clock ceilings predict and the opposite of what degradation predicts. Better still, each mode landed in the same place regardless of when it ran:

| mode | first session | reversed | position first | position reversed |
|---|---:|---:|:--:|:--:|
| 15W | 0.294 | 0.293 | 2nd | 2nd |
| 25W | 0.338 | 0.337 | 3rd | 1st |
| MAXN_SUPER | 0.269 | 0.258 | 1st | 3rd |

25W moved from last to first and gave the same number. MAXN_SUPER moved from first to last and got slightly *faster*, which argues against degradation anyway.

Junction temperature, meanwhile, tracks session position rather than power mode. Reversing the order moved the warm block along with it, confirming that in both directions.

### MAXN_SUPER is bimodal, and that faked a result

At MAXN_SUPER, runs land in one of two states: a fast group around 0.256ms and a slow group around 0.33ms. Both environments hit the same speed in each state; what differs is how often each lands in the slow one.

| | runs in the fast group | median |
|---|---:|---:|
| first session, native | 24 / 50 | 0.284 |
| first session, container | 37 / 50 | 0.264 |
| reversed, native | 14 / 25 | 0.258 |
| reversed, container | 17 / 25 | 0.259 |

That mixing difference *is* the -7.38% gap. Restrict the first session to matched states and it becomes +0.20%; the reversed session split more evenly and the gap disappeared on its own. 15W and 25W show nothing like this: 25W's per-run medians span 0.009ms.

MAXN_SUPER is the only preset with no clock cap at all, so run-to-run variation in the achieved boost clock is the obvious suspect. Untested: confirming it means logging *achieved* clocks during a run, not the ceilings from the config file.

### Tail behaviour is real, reproducible, and unexplained

Counting runs whose tail spikes (p95 > 0.7ms, roughly double the typical p50):

| power mode | first session (of 50) | reversed (of 25) |
|---|---|---|
| 15W | native 3, container 12 | native 1, container 8 |
| 25W | native 25, container 7 | native 18, container 0 |
| MAXN_SUPER | native 22, container 12 | native 9, container 7 |

Native runs spikier at 25W, container spikier at 15W, in both sessions. That is the opposite of the usual assumption that containerisation adds jitter, and it replicates, so it isn't one afternoon's noise.

It affects throughput but not medians, because throughput is measured over the whole 10,000-iteration wall clock: container is ahead by 4.5% at 25W and 8.4% at MAXN_SUPER, and behind by 3.9% at 15W, the one mode where native had the cleaner tail.

Two different things are mixed in that table, though. At 15W and 25W a spiky run has the same median as a clean one (0.295 vs 0.294; 0.339 vs 0.338), so those are genuinely isolated slow operations. At MAXN_SUPER a spiky run has a median of 0.304 against 0.260, so there the flag is really picking up the slow population from the section above.

I have no explanation for the 15W/25W asymmetry. Nothing captured correlates with it: temperature and RAM both sit at r ≈ 0.00 to 0.03. Going further needs per-operation latencies rather than percentiles, so the slow operations can be located in time instead of only counted.

## Files in this directory

- `analysis.ipynb` — the investigation behind the conclusions above, organised around four questions: does the container cost anything, why is 25W slower than 15W, can I trust that given the run order, and what's happening in the tails. It runs top to bottom from both CSVs and holds every plot and correlation this section leans on. New questions get worked out there; this README is where the answers get written up.
- `raw/`, `raw-reversed/` — one JSON report per run: full metadata (device, L4T/JetPack, ORT version, image ID, run ID, timestamps), latency stats, throughput, and the telemetry summary. One directory per session, so the two are never aggregated together by accident. They sit in subfolders so 450 run files don't bury this README.
- `summary.csv`, `summary-reversed.csv` — every run flattened to one row, generated by `scripts/summarize.py` from the matching `raw` directory. At this many runs a hand-maintained markdown table would stop being an honest summary of the underlying data.
