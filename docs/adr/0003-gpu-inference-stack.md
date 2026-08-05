# ADR-0003: Choosing a GPU inference stack

**Status:** Accepted
**Date:** 2026-07-29
**Chapter:** docker-gpu

## Context

I need `onnxruntime-gpu` in order to run ONNX models with GPU acceleration. The problem is finding a suitable wheel. The official [`onnxruntime` package on PyPI](https://onnxruntime.ai/docs/install/) is CPU-only everywhere, on any platform — it never has a CUDA execution provider compiled in. So I looked for a Jetson-specific GPU wheel index instead, and found `pypi.jetson-ai-lab.io`. There's no dedicated tree for BSP r39 (JetPack 7) there yet — the closest match is the generic `sbsa` (arm64 server) CUDA line, not an r39-specific build, which already means it isn't an exact match for this device's CUDA 13.3. After using that index for some days, it went down entirely (`502` from the root URL), so I had to find an alternative.

## Options considered

1. **Jetson AI Lab index wheel (`sbsa/cu130`)** — the wheel I was already using before the outage. Downside: the index going down is a real, materialized availability risk, not hypothetical — I'd have to wait for it to come back with no ETA. Separately, even while it was up, `cu130` was never an exact match for this container's CUDA 13.3 to begin with, the same kind of minor-version bet ADR-0002 already accepts elsewhere.
2. **Ultralytics-mirrored wheel** — the same `onnxruntime_gpu==1.24.0` `cp312` wheel, re-hosted as a GitHub release asset under `ultralytics/assets`. It isn't a different, more limited build — it's the identical artifact to option 1, just served from somewhere still reachable. The real downside is provenance: a non-canonical third-party mirror with no SLA, that could disappear or change without notice.
3. **Compile `onnxruntime-gpu` from source** — build exactly the version and CUDA target I want. Downside: real resource cost. `jetson-containers`' own build script (a working, Jetson-specific reference) reserves roughly 8GB of overhead plus ~6GB per parallel compile job — on an 8GB Orin Nano, that leaves no real headroom even at `--parallel 1`, meaning the build would lean heavily on swap. Impractical to pursue alongside everything else in this chapter right now.

## Decision

I'm going with the Ultralytics-mirrored wheel (`onnxruntime-gpu==1.24.0`, `cp312`) for now. In the future I might revisit this to get onto a newer ORT release and a newer Python version, but for now I'm accepting the older, pinned combination to stay unblocked.

## Consequences

**Gains:**

- Got unblocked immediately, allowing me to move forward with the rest of the chapter.
- The active CUDA execution provider is verified after construction (`GpuChecker` checks `session.get_providers()`), not just assumed from what onnxruntime reports as "available."

**Costs / risks accepted:**

- Pinned to `onnxruntime-gpu` 1.24.0 (built against CUDA 13.0, not this container's actual 13.3) and Python 3.12, until this is revisited.
- Depends on a third-party GitHub release asset staying available — no SLA, could disappear or change without warning.
- `make bench-native` needs manual host `apt` packages a clean clone doesn't have by default (see [`../../docker-gpu/host-requirements.txt`](../../docker-gpu/host-requirements.txt)) — unlike `make bench-container`, it isn't zero-setup.

**Revisit when:**

- The Jetson AI Lab index comes back with a JetPack-7-matching tree, or
- The [official ONNX Runtime CUDA 13 nightly/release feed](https://onnxruntime.ai/docs/install/) publishes a Linux ARM64 GPU wheel for the Python version this project targets — cheaper to check periodically than to compile from source, or
- The Ultralytics mirror disappears or changes, forcing the issue, or
- I get interested in using a more recent ORT/Python version badly enough to compile from source.
