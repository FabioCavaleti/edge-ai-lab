# Notes

The story of building this chapter: what happened, what broke, and what fixed it. General Docker theory and how Jetson GPU access works conceptually live in [`fundamentals.md`](fundamentals.md); this file is the narrative.

## Early experiments

The first round of exploration is recorded as I ran it in [`experiments.ipynb`](./experiments.ipynb): pulling different base images, and working out why the NVIDIA runtime panicked on one CUDA version but not another. That notebook is the raw evidence, this file is the interpretation.

The first problem I hit was an error from `nvidia-container`: `libnvrm_gpu.so: NvRmGpuLibOpen failed, error=4`. It turned out to be a bad initialization; a reboot solved it.

An interesting discovery while building the system-info endpoint: it reads uptime from `/proc/uptime`. Even when running inside a container, that value reflects the _host's_ uptime, not the container's. `/proc/uptime` is not namespaced the way I assumed it would be.

## Getting a real GPU execution provider working

This was the most involved part of the chapter, and it happened in layers. Each fix exposed the next problem underneath it.

**The onnxruntime-gpu wheel.** Plain `onnxruntime` from PyPI is CPU-only everywhere, on every platform. It has never had a CUDA execution provider compiled in. Jetson-specific GPU wheels for AArch64 live on a separate index, `pypi.jetson-ai-lab.io`, not on PyPI itself. That index went down while I was working on this (a `502` from the root URL), so I could not browse it for the right subtree for this exact JetPack/CUDA combination. As a stopgap, I found the same `1.24.0` wheel mirrored as a GitHub release asset under `ultralytics/assets`. Ultralytics ships Jetson deployment guides for YOLO, and evidently rehosts this exact wheel for its own users. That unblocked things, but it is an old version and `cp312`-only, which is why this project is pinned to Python 3.12 rather than something newer. Compiling a current version from source (matching upstream's official CUDA 13.0/cuDNN 9 target for ONNX Runtime 1.27+) is deferred mostly because I determined that an NVIDIA Jetson Orin Nano does not have enough memory to run the workload. Even using only one core would require a lot of the swap space created during setup.

**IR version mismatch.** With that older wheel in place, model loading started failing with `Unsupported model IR version: 13, max supported IR version: 12`. The `onnx` package (used to _generate_ the tiny benchmark model) has no upper version pin, so it had drifted ahead of what the old `onnxruntime-gpu` wheel could read. The writer became newer than the reader. I fixed this by capping `model.ir_version = 12` explicitly when building the model, rather than trying to pin `onnx` itself to an old release.

**Missing cuDNN in the container.** Once the model loaded, session creation still failed. There was no CUDA execution provider, even though CUDA itself was visible. The `-runtime` CUDA base image does not ship cuDNN at all, only the CUDA runtime libraries. This is `fundamentals.md`'s driver-injection boundary showing up concretely: cuDNN is not something `nvidia-container-runtime` injects from the host; it is something the _image_ has to bring itself. I fixed this with `apt-get install libcudnn9-cuda-13` in the Dockerfile.

**The same problem, one level deeper, on the host.** Running the benchmark natively (outside any container) hit the same class of failure, except the host had never had the CUDA math libraries installed at all, only the Tegra-level driver packages JetPack installs by default (`nvidia-l4t-cuda*`). First, `libcublasLt.so.13` was missing, then `libcufft.so.12`; I resolved each one by installing the matching package from NVIDIA's own Jetson apt repository (already configured on this device, just never populated). Rather than keep chasing individual `.so` files one crash at a time, `cuda-libraries-13-2` turned out to be the real fix: a metapackage that pulls in the complete CUDA math-library set (cuBLAS, cuFFT, cuSOLVER, cuSPARSE, and more) in one shot, matching what the container's base image already ships as a complete unit.

## Why `app/` is its own uv project

`app/` has its own `pyproject.toml` and `uv.lock`, and is deliberately not a workspace member of the repo root. That looked like pointless duplication at first, since uv workspaces exist precisely to share one lockfile across several projects.

The reason is the Docker build context. The Dockerfile copies `app/` in and runs `uv sync --frozen` against the lockfile it finds there. In a workspace, the authoritative lockfile lives at the repo root, outside that context, so the build would either need the whole repository as its context or a lockfile it cannot see. Keeping `app/` standalone means the thing being built carries everything needed to build it.

The two environments also want different dependencies. The root project is the Jupyter environment I use for analysis, with pandas and plotting libraries in it. None of that belongs in a service image whose only job is to run one ONNX session. Keeping them separate means the runtime image can't accidentally inherit an analysis dependency.

The cost is real but small: `scripts/summarize.py` needs pandas, so it lives outside `app/` in `docker-gpu/scripts/` and runs from the root environment instead.

## A multi-stage build trap: the venv survives, the interpreter does not

By default, `uv python install` installs its managed Python interpreter _outside_ the project directory (typically under `~/.local/share/uv/python/`). In a multi-stage Dockerfile, if a later stage copies only the project directory forward (`COPY --from=builder /app /app`), the venv it copied still has a symlink pointing to the now-missing interpreter path. It's the same class of bug as a venv breaking after its containing folder is moved, just triggered by a build-stage boundary instead of an `mv`. Using the distro's own `python3` (installed identically via `apt-get install python3` in both the `builder` and `runtime` stages) avoids this: `uv` links against a Python installation that is guaranteed to exist wherever `/app` ends up.

## Thermal zones are not all populated

`read_thermal_zones()` originally crashed on some of this board's thermal zones. `cv0-thermal`, `cv1-thermal`, and `cv2-thermal` (the vision/DLA cores) have a `type` file, but reading `temp` raises `OSError: [Errno 61] No data available`. Not every zone has a live sensor behind it. I fixed this by catching `OSError` specifically around that read and by only asking for the zones actually needed (`cpu-thermal`, `gpu-thermal`, `tj-thermal`) instead of reading every zone and discarding what is irrelevant.

**Why `tj-thermal` is one of those zones.** Jetson is a System on Chip: one package with CPU cores, GPU cores, memory controllers, and everything else built onto a single die. It's a tiny slice of semiconductor holding the electronic circuits for all of those components, billions of transistors sharing the same physical substrate. Each functional block has its own thermal zone, which is what `cpu-thermal` and `gpu-thermal` report. But there's also a single **junction temperature (Tj)**: the temperature of the die itself, at whichever point on it is currently hottest. The SoC is always measuring Tj, and throttles clocks based on that value, not on any individual block's sensor. A hot spot anywhere on the die threatens the whole package, not just the block underneath it.

Tj started out as something only `benchmark.py`'s `TelemetrySampler` read, because it's the number that actually answers whether a run was thermally throttled. That's exactly what the power-mode results in `results/README.md` lean on, and something `cpu_temp`/`gpu_temp` alone can't tell me. `tegrastats` reports the same value as its `tj@XX.XC` field, so what the API returns lines up with what the built-in tool shows. It turned out useful enough that it wasn't worth keeping benchmark-only: `/system` now reads the exact same three zones through one shared `system.ZONES` definition, instead of the API and the benchmark each keeping their own list that could quietly drift apart.

## Health, readiness, and liveness

Liveness is about whether the service is running at all. An API that is up is alive, whether or not it is ready to serve requests. Readiness is about whether the service can actually serve requests right now. This service depends on the GPU to run inference, so it is only ready once a model is loaded onto the GPU and warmed up.

The `/gpu` endpoint reflects that: it runs a real inference on the already-loaded session and returns the active provider, the operation latency, and status. Temperatures are a separate concern, reported by `/system`. The important design choice is that it's **fail-fast**: GPU loading and model warm-up happen in the application's lifespan, at startup. If anything is wrong with the GPU drivers or model configuration, the process fails immediately on boot instead of appearing to start successfully and only failing on the first real request.

On top of that, Compose has a health check that continuously hits `/gpu`, plus `restart: unless-stopped`. Together, they provide two different failure behaviors on purpose:

- If the service breaks during startup, the container restarts automatically.
- If the GPU stops working _after_ a successful startup, the container is **not** restarted — restart policies react to the process dying, not to health status — but the container's health status changes to unhealthy, which is what monitoring is supposed to catch.

## Testing philosophy

The test suite mocks the GPU entirely (`FakeGpuChecker` in `tests/conftest.py`) rather than requiring real CUDA hardware to run. Tests need to pass on any machine, including one with no GPU at all, and mocking makes that possible. The trade-off is explicit: these tests prove the *contract* (startup fails cleanly, `/gpu` returns 503 after a post-startup failure, and `close()` runs on shutdown) but never exercise the real ONNX Runtime CUDA path. That is validated separately by running the container. A mocked test suite is not a substitute for it.

The parser functions in `services/system.py` (`read_meminfo`, `read_thermal_zones`, and `read_uptime`) accept an injectable path parameter specifically so they can be tested directly against fake `/proc`/`/sys` files in a temporary directory, rather than only through the API layer with the whole function replaced by a mock. That is a stronger kind of test. It exercises the actual parsing logic, including the thermal-zone `ENODATA` edge case above, instead of just asserting that the function was called.

## Benchmark results

Full methodology, numbers and interpretation live in [`results/README.md`](results/README.md). What belongs here is why the benchmark is built the way it is.

The first measured set was 300 runs: 50 repetitions per condition, native and container, at three power modes. The repetition count is the part that matters. A single run produces a clean-looking JSON report with percentiles in it, and that makes it very easy to read a real effect into what is only run-to-run noise. At 50 repetitions I can compare the gap between two conditions against the spread within one condition, and that comparison is what the results section actually leans on.

Two other decisions came out of the same worry. Native and container runs are interleaved within each power mode instead of running as two separate blocks, so any drift over the session hits both arms rather than loading onto the comparison I care about. And telemetry is sampled by the benchmark process itself, on a background thread, so temperatures land in the same JSON file as the latencies they describe and never have to be matched up afterwards.

**The confound I only noticed afterwards.** Switching `nvpmodel` needs `sudo`, so I ran the modes in blocks: all of MAXN_SUPER, then all of 15W, then all of 25W. That happens to be the exact order the clock-ceiling explanation predicts, fastest to slowest. Which means a device that simply got slower over the afternoon would have produced my results just as well, and no amount of staring at that session could separate the two.

The fix was cheap once I saw it: run the whole thing again with the modes in reverse. Now the two explanations disagree — clocks predict latency falling across the session, degradation predicts it rising. It fell. That's what `results/raw-reversed/` is, and why `make bench-sweep` takes a `RAW_SUBDIR` now, so a second session can't land on top of the first and get silently blended into it by `summarize.py`.

The lesson I'd keep: I had already written down "power modes were run sequentially, not randomized" as a limitation and moved on. Writing a limitation down is not the same as testing it, and the test here cost one morning.
