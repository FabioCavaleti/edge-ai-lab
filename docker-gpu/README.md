# Docker + GPU: A Real CUDA Health Check on Jetson

## What and why

A FastAPI service (`/health`, `/system`, `/gpu`) running in a Docker container on a Jetson Orin Nano.

I wanted to prove something narrower than "Docker works on Jetson": that a container can run a **real** CUDA operation through ONNX Runtime's CUDA execution provider. Reporting that a driver is present is easy and proves very little. This is the first applied chapter of the repo, and I also wanted to measure whether deploying a GPU workload this way costs anything, instead of assuming it doesn't.

## Environment tested

- Jetson Orin Nano, 8GB
- JetPack 7.2 / L4T R39.2.0 ([ADR-0001](../docs/adr/0001-jetpack_version.md))
- Base image: `nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04` ([ADR-0002](../docs/adr/0002-docker-base-image.md))
- `onnxruntime-gpu` 1.24.0, Python 3.12 — why this specific combination: [`notes.md`](notes.md)

## Architecture

**Lifecycle.** `GpuChecker` is built once at startup, in the FastAPI app's `lifespan`, rather than per request. Construction opens a real CUDA session and makes a warm-up call. If anything about the GPU or the model is broken, the process dies on boot instead of appearing to start and then failing on the first real request. `/health` never touches the GPU, so it stays cheap as a liveness check. `/gpu` runs a real operation on every call, which makes it a readiness check. Full reasoning in [`notes.md`](notes.md#health-readiness-and-liveness).

**Endpoints:**
- `GET /health` — liveness, no GPU access.
- `GET /system` — RAM, uptime, CPU/GPU temperature, read from `/proc` and `/sys`.
- `GET /gpu` — runs a real 256×256 MatMul through the CUDA execution provider. Returns the measured latency and the provider actually in use, not the one ONNX Runtime reports as available.

**API contract:**

```jsonc
// GET /health
{"status": "ok", "version": "0.1.0"}

// GET /system — temperatures are null if a zone can't be read; uptime is the
// HOST's uptime even from inside the container, /proc/uptime isn't namespaced.
// tj_temp_c is the SoC junction temperature (what actually governs throttling)
// - see notes.md for why it's tracked alongside the two per-block sensors.
{"ram_used_mb": 2157, "ram_total_mb": 7546, "cpu_temp_c": 47.656, "gpu_temp_c": 46.25, "tj_temp_c": 47.968, "uptime_s": 136556.51}

// GET /gpu — ram_*_mb is really MiB (kB from /proc/meminfo, divided by 1024)
{"provider": "CUDAExecutionProvider", "op_latency_ms": 0.225, "status": "ok"}
```

If inference fails after a successful startup, `/gpu` returns **503** instead of the JSON above: the route translates `GpuNotAvailable`. A failure during startup kills the process outright, as described under Lifecycle. `/docs` serves the generated OpenAPI schema for all three routes. None of them require authentication.

**Docker stages** ([`Dockerfile`](Dockerfile)):
- `cuda-base` — shared CUDA + cuDNN + `python3` layer; `builder` and `runtime` both extend it so the two can't silently drift on these versions.
- `builder` — never shipped; installs dependencies with `uv`, generates the benchmark model.
- `runtime` — what ships (**7.38GB**). No `uv`, no `curl`, no build tooling.
- `dev` — extends `builder`, keeps the full toolchain plus `pytest` for iteration (**8.03GB**).

I use multi-stage here so the image that runs never carries the tools used to build it. I can't tell you how many GB that saved, because I never built a single-stage version to compare against.

**Build and cache design.** The Dockerfile uses the standard cache-friendly ordering. The manifest (`pyproject.toml`/`uv.lock`) is copied and synced *before* the application source, so editing code doesn't invalidate the dependency layer. That sync also uses a BuildKit cache mount for `uv`'s own cache, which is separate from the layer cache. `.dockerignore` keeps local venvs, generated models, and notebooks out of the build context. And `cuda-base` exists so `builder` and `runtime` install cuDNN and `python3` from the same instruction, instead of two `apt-get install` lines that could drift apart.

Smart caching buys build time and spends disk. On this device the runtime and dev images share about 6.49GB of layers, with 884MB and 1.54GB unique to each. But the BuildKit cache behind all of that had grown to around **66GB** on the host. `docker builder prune` reclaims it. I left it out of `make clean` on purpose, because it's destructive and reaches well outside this chapter. `make clean` only removes the images and containers built here.

## How to run it (clean clone)

```bash
cd docker-gpu
make runtime                 # or: make dev
docker compose up -d         # healthcheck + restart: unless-stopped
curl localhost:8000/health
curl localhost:8000/system
curl localhost:8000/gpu
```

## Validation

- **The CUDA provider is verified, not assumed.** `GpuChecker` checks `session.get_providers()` *after* construction. That catches the case where ONNX Runtime quietly falls back to CPU while still listing the provider as "available."
- **12 automated tests** (`make test`) with the GPU mocked. They cover the API layer, the lifecycle contract (startup failure vs. a post-startup 503), and the `/proc` and `/sys` parsers directly, including the thermal-zone `ENODATA` edge case. The real CUDA path is validated by running the container, not by the test suite. See [`app/README.md`](app/README.md) for how to run them.
- **Compose health and restart behavior, checked with a real reboot.** I ran `sudo reboot` rather than reasoning about it. The container came back on its own with no manual command and reached `healthy` in **~5.1 seconds**, measured from its `StartedAt` timestamp to the first successful healthcheck. The semantics are in [Docker's Compose reference](https://docs.docker.com/reference/compose-file/services/): `restart: unless-stopped` reacts to the process dying, not to health status. I keep those two as separate signals on purpose (see `notes.md`).
- **`NVIDIA_DISABLE_REQUIRE` is load-bearing for this Compose service.** I removed it, with `gpus: all` still present, and the driver-compatibility panic from ADR-0002 came straight back.

  It doesn't generalize cleanly, though. I also tested the untouched upstream image with a raw `docker run` (see `experiments.ipynb`). There, `--gpus all` on its own, with no `NVIDIA_DISABLE_REQUIRE` at all, gets past the same check through a different mechanism: Docker's GPU device-request handling surfaces the driver info the check wants, instead of skipping the check. I don't know why the Compose service and the raw image disagree. ADR-0002 records what I do and don't know about it.

  Removing only `gpus: all` and keeping `NVIDIA_DISABLE_REQUIRE` changed nothing here, which makes sense: this host's Docker daemon already defaults to the `nvidia` runtime. I keep `gpus:` anyway, so the Compose file still works on a host where that default isn't set.

## Results

Full methodology and interpretation live in [`results/README.md`](results/README.md). Two sessions, 450 runs, native and container at three power modes. The second session reruns the modes in reverse order to break a confound in the first.

No container penalty I can measure. At every power mode the native-vs-container gap in median latency is smaller than the run-to-run spread inside either environment, and the sign doesn't hold across the two sessions.

Latency doesn't scale with power mode the way the names suggest. 25W is the slowest of the three, not MAXN_SUPER. That isn't an anomaly: 25W's CPU clock ceiling (1.344 GHz) is genuinely lower than 15W's (1.4976 GHz), even though its GPU and memory ceilings are higher. Ranking the modes by CPU ceiling predicts the measured ordering exactly, which is what you'd expect if an operation this small is dominated by CPU-side dispatch rather than GPU compute.

The reversed session confirmed that. Its correlation between run order and latency came out at -0.64 against +0.60 for the first session, and each mode landed on the same latency regardless of where in the session it ran. So it's the clock ceilings, not the running order.

Two things I still can't explain. MAXN_SUPER, the only preset with no clock cap, splits its runs into a fast group and a slow group about 30% apart — and the largest environment gap I measured turned out to be a difference in how many runs fell into each, not a container effect. And tail behaviour is asymmetric in a way that replicates across both sessions without any explanation I can find: native runs spikier at 25W, container spikier at 15W.

## What went wrong

The full troubleshooting record is in [`notes.md`](notes.md): a third-party package index going down mid-chapter, missing CUDA math libraries on both the container and the host, a multi-stage Docker trap where a venv outlives the interpreter it points to, and more.

## Decisions

- [ADR-0001](../docs/adr/0001-jetpack_version.md) — JetPack version.
- [ADR-0002](../docs/adr/0002-docker-base-image.md) — Docker base image.
- [ADR-0003](../docs/adr/0003-gpu-inference-stack.md) — GPU inference stack (the `onnxruntime-gpu` package source).
- The standalone `uv` project layout was also a real, deliberate decision made in this chapter, currently documented narratively in `notes.md` rather than as a formal ADR.

## Limitations

- The `/gpu` check is a synthetic 256×256 MatMul, not a real model. It proves the CUDA execution provider works. It says nothing about how a production workload will perform.
- Measured on one device, one JetPack version, one power range. Nothing here generalizes to a different Jetson SKU or JetPack line without re-measuring.
- Docker's health status is a single-container signal, not an orchestrator. A healthcheck plus `restart: unless-stopped` is not Kubernetes-style self-healing across replicas.
- `make bench-native` needs CUDA math libraries installed on the host (`libcudnn9-cuda-13`, `cuda-libraries-13-2`). Unlike `make bench-container`, it does not work on a clean clone. See `notes.md` for why.
- `onnxruntime-gpu` is pinned to an older mirrored wheel (1.24.0), not the current upstream release. `notes.md` has the reason and what I plan to do about it.
- **This is a lab service, not a deployable one.** The container runs as root, publishes port 8000 on all host interfaces, has no authentication, returns system telemetry to anyone who can reach it, and disables an image compatibility guard (`NVIDIA_DISABLE_REQUIRE`). That's fine for a device on a private Tailscale network that I'm developing against directly. It would not be fine behind a public interface. Hardening is out of scope here and belongs in a later security chapter.

## Next

Compiling `onnxruntime-gpu` from source is the main piece of unfinished business. I deferred it because the Orin Nano's memory and swap made it impractical to attempt alongside everything else in this chapter (see `notes.md`). After that, the next chapter moves from "prove a GPU op works in a container" to a real inference API.
