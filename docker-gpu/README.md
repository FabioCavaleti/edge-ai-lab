# Docker + GPU: A Real CUDA Health Check on Jetson

## What and why

A FastAPI service (`/health`, `/system`, `/gpu`) running in a Docker container on a Jetson Orin Nano, proving something narrower and more useful than "Docker works on Jetson": that a container can perform a **real** CUDA operation through ONNX Runtime's CUDA execution provider — not just report that a driver is present. This is the first applied chapter of this repo; it exists to establish, with actual measurements, that a GPU workload deployed this way is reproducible and its overhead (if any) is known, not assumed.

## Environment tested

- Jetson Orin Nano, 8GB
- JetPack 7.2 / L4T R39.2.0 ([ADR-0001](../docs/adr/0001-jetpack_version.md))
- Base image: `nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04` ([ADR-0002](../docs/adr/0002-docker-base-image.md))
- `onnxruntime-gpu` 1.24.0, Python 3.12 — why this specific combination: [`notes.md`](notes.md)

## Architecture

**Lifecycle.** `GpuChecker` is built once, in the FastAPI app's `lifespan`, at startup — not per request. Construction includes a real CUDA session and a warm-up call; if anything about the GPU or model is broken, the process fails immediately on boot instead of appearing to start and only failing on the first real request. `/health` never touches the GPU (cheap liveness); `/gpu` performs a real operation on every call (readiness). Full reasoning in [`notes.md`](notes.md#health-readiness-and-liveness).

**Endpoints:**
- `GET /health` — liveness, no GPU access.
- `GET /system` — RAM, uptime, CPU/GPU temperature, read from `/proc` and `/sys`.
- `GET /gpu` — runs a real 256×256 MatMul through the CUDA execution provider, returns the measured latency and the provider actually in use, not just what's reported as available.

**API contract**, the details a reader would otherwise have to read code to find:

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

`/gpu` returns **503**, not the JSON above, if inference fails after a successful startup (`GpuNotAvailable` translated by the route — startup itself fails the process outright, see Lifecycle above). `/docs` serves the generated OpenAPI schema for all three routes. None of the three require authentication.

**Docker stages** ([`Dockerfile`](Dockerfile)):
- `cuda-base` — shared CUDA + cuDNN + `python3` layer; `builder` and `runtime` both extend it so the two can't silently drift on these versions.
- `builder` — never shipped; installs dependencies with `uv`, generates the benchmark model.
- `runtime` — what ships (**7.38GB**). No `uv`, no `curl`, no build tooling — only what's needed to run.
- `dev` — extends `builder`; keeps the full toolchain plus `pytest` for iteration (**8.03GB**).

Multi-stage exists specifically so the image that runs in production never carries the tools used to build it. No claim is made here about GB "saved" by multi-stage — there's no preserved single-stage baseline to compare against, only the runtime/dev split that does exist.

**Build and cache design.** The Dockerfile follows the standard cache-friendly ordering: the manifest (`pyproject.toml`/`uv.lock`) is copied and synced *before* application source, so touching only source code doesn't invalidate the dependency-install layer; that dependency sync itself uses a BuildKit cache mount for `uv`'s own cache, separate from the layer cache; `.dockerignore` keeps local venvs, generated models, and notebooks out of the build context entirely; and `cuda-base` exists specifically so `builder` and `runtime` install cuDNN/`python3` from the exact same instruction, rather than two independent `apt-get install` lines that could quietly drift apart over time.

The trade-off worth stating plainly: **smart caching buys build time and spends disk.** On this device, the runtime and dev images share about 6.49GB of layers (884MB and 1.54GB unique to each, respectively) — but the BuildKit cache backing all of that sat around **66GB** on the host. `docker builder prune` reclaims it, but it's a manual, destructive maintenance command — deliberately *not* wired into `make clean`, which only removes this chapter's own images and containers.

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

- **CUDA provider is verified, not assumed** — `GpuChecker` checks `session.get_providers()` *after* construction, catching the case where ONNX Runtime silently falls back to CPU while still listing the provider as "available."
- **12 automated tests** (`make test`) cover the API layer, the lifecycle contract — startup failure vs. a post-startup 503 — and the `/proc`/`/sys` parsers directly (including the thermal-zone `ENODATA` edge case), with the GPU mocked. The real CUDA path is validated by actually running the container, not by the test suite; see [`app/README.md`](app/README.md) for how to run them.
- **Compose health/restart, verified with a real reboot**, not just reasoned about: after `sudo reboot`, the container came back automatically with no manual command and reached `healthy` in **~5.1 seconds**, measured from the container's real `StartedAt` timestamp to its first successful healthcheck. Semantics per [Docker's own Compose reference](https://docs.docker.com/reference/compose-file/services/): `restart: unless-stopped` reacts to the process dying, not to health status — the two are deliberately separate signals here (see `notes.md`).
- **The `NVIDIA_DISABLE_REQUIRE` workaround is confirmed load-bearing for this Compose service, not cargo-culted**: removing it, with `gpus: all` still present, reproduces the original driver-compatibility panic from ADR-0002. Worth being precise here, because it doesn't generalize cleanly: a raw `docker run` test against the untouched upstream image (see `experiments.ipynb`) found `--gpus all` *alone* — no `NVIDIA_DISABLE_REQUIRE` — also gets past the same compatibility check, through a different mechanism (Docker's own GPU device-request handling surfacing the driver info the check needs, rather than skipping the check). Why the Compose service and the raw image disagree isn't resolved — see ADR-0002. Removing only `gpus: all` (keeping `NVIDIA_DISABLE_REQUIRE`) had no visible effect on its own in the Compose test, which is expected since this host's Docker daemon already defaults to the `nvidia` runtime — but `--gpus`/`gpus:` is still correct to keep for portability to a host where that default isn't set.

## Results

Full methodology and interpretation: [`results/README.md`](results/README.md). Headline, from 60 runs (10 repetitions × native/container × three power modes, revision-clean, telemetry recorded in-process): at every power mode, the native/container median latency gap is smaller than the run-to-run spread within either environment — this data doesn't show a container penalty large enough to distinguish from measurement noise. A more surprising, better-supported-than-before finding is also in there: latency doesn't scale monotonically with power mode (25W is the slowest of the three, not MAXN_SUPER), and one real methodology gap — power modes were run sequentially rather than randomized, confounding MAXN_SUPER's higher peak temperature with cumulative session warm-up — is stated plainly rather than smoothed over. This replaces an earlier four-run set that had real provenance problems and was deleted rather than published with a caveat.

## What went wrong

The real troubleshooting record — a third-party package index going down mid-chapter, missing CUDA math libraries on both the container and the host, a multi-stage Docker trap where a venv outlives the interpreter it points to, and more — is in [`notes.md`](notes.md). It's written up there in full rather than summarized here, because the reasoning behind each fix is worth reading in context, not compressed into a bullet list.

## Decisions

- [ADR-0001](../docs/adr/0001-jetpack_version.md) — JetPack version.
- [ADR-0002](../docs/adr/0002-docker-base-image.md) — Docker base image.
- [ADR-0003](../docs/adr/0003-gpu-inference-stack.md) — GPU inference stack (the `onnxruntime-gpu` package source).
- The standalone `uv` project layout was also a real, deliberate decision made in this chapter, currently documented narratively in `notes.md` rather than as a formal ADR.

## Limitations

- The `/gpu` check is a synthetic 256×256 MatMul, not a real model — it proves the CUDA execution provider works, not that any particular production workload will perform a given way.
- Measured on one device, one JetPack version, one power range. Nothing here generalizes to a different Jetson SKU or JetPack line without re-measuring.
- Docker's own health status is a single-container signal, not an orchestrator — a healthcheck plus `restart: unless-stopped` is not the same thing as Kubernetes-style self-healing across replicas.
- `make bench-native` needs CUDA math libraries manually installed on the host (`libcudnn9-cuda-13`, `cuda-libraries-13-2`) — unlike `make bench-container`, it does not work out of the box on a clean clone. See `notes.md` for why.
- `onnxruntime-gpu` is pinned to an older mirrored wheel (1.24.0), not the current upstream release — see `notes.md` for why, and the deferred plan around it.
- **This is a lab service, not a deployable one.** The container runs as root, publishes port 8000 on all host interfaces, has no authentication, returns system telemetry to anyone who can reach it, and disables an image compatibility guard (`NVIDIA_DISABLE_REQUIRE`). All of that is fine for a device on a private/Tailscale network being developed against directly — it would not be fine as-is behind a public interface. Hardening is explicitly out of scope here and belongs in a later security-focused chapter.

## Next

Compiling `onnxruntime-gpu` from source is the most likely piece of unfinished business here — deferred because the Orin Nano's available memory and swap made it impractical to pursue alongside everything else in this chapter (see `notes.md`). Beyond that, the next chapter moves from "prove a GPU op works in a container" to a real inference API.
