# Edge AI Lab — Jetson Orin Nano

A practical learning and engineering lab for Edge AI on the NVIDIA Jetson Orin Nano: real setup notes, verified commands, and applied chapters. This is not a polished framework or a private roadmap — everything here either happened on real hardware or was verified against it.

## Chapters

| Chapter                              | Covers                                                                                                                                                                               | Status      |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------- |
| [`setup/`](setup/README.md)          | Flashing, first access, Docker + the NVIDIA container runtime, headless mode, swap, Tailscale                                                                                        | Done        |
| [`docker-gpu/`](docker-gpu/README.md) | A FastAPI service proving a real CUDA execution provider works inside a Jetson container — multi-stage Docker build, Compose health/restart behavior, native-vs-container benchmarks | Done        |

Every chapter follows the same shape (see "How this repo is organized" below), so once you know how to read one, you know how to read all of them.

## Why this exists

Running AI models on edge devices is not only about model accuracy. A real Edge AI system also depends on hardware constraints, OS setup, GPU runtime configuration, containerized deployment, memory limitations, inference performance, observability, security, and maintainability. This repository documents those practical details as they're actually encountered — including the parts that went wrong — rather than as an idealized how-to.

## Environment and tooling

- **Device**: Jetson Orin Nano (8GB)
- **JetPack / L4T**: 7.2 / r39.2 — a deliberate choice for a learning-focused repo (newest available stack and tooling) over JetPack 6's production maturity. See [ADR-0001](docs/adr/0001-jetpack_version.md) for the full trade-off, including the costs accepted (less mature third-party tooling, thinner documentation).
- **Docker + NVIDIA Container Toolkit**: the NVIDIA runtime is configured as Docker's default on this device (see `setup/`), so GPU-enabled containers work without extra flags here — but chapters still document the portable `--gpus`/`gpus:` form explicitly, for portability to a host where that default isn't set. `docker-gpu`'s base image also needs `--gpus all` or `NVIDIA_DISABLE_REQUIRE=1` to get past a driver-compatibility check (see ADR-0002) — two different flags that resolve it through two different mechanisms, not one required flag and one irrelevant one.
- **uv**: Python dependency and project management, used both for the root Jupyter exploration environment and independently inside each chapter's own application code.
- Base image and per-chapter tool choices are versioned deliberately, not assumed — e.g. [ADR-0002](docs/adr/0002-docker-base-image.md) on the Docker base image used in `docker-gpu/`. Check each chapter's own ADRs rather than assuming one version applies everywhere; JetPack 7 is new enough that guidance is still shifting chapter to chapter.

## Decision records (ADRs)

Hard-to-reverse technical decisions — which JetPack version, which base image, how a project is laid out — are written up as ADRs instead of being buried in a commit message or a code comment: the context that forced the decision, the real options considered (with their actual downsides, not just the winner's), the decision itself, and the consequences accepted. See [`docs/adr/README.md`](docs/adr/README.md) for the full index and the process for adding a new one.

## How this repo is organized

Every chapter follows the same three-piece shape:

- **`README.md`** — the front door: what it covers, why it matters for Edge AI, how to reproduce it, what can go wrong, what the trade-offs were.
- **`notes.md`** — the narrative log: what happened, what broke, what fixed it, in the order it actually happened. Not cleaned up into a tutorial after the fact.
- **[`commands.md`](commands.md)** — a shared, repo-wide command reference.

## Verification

[`setup/scripts/verify-setup.sh`](setup/scripts/verify-setup.sh) is a read-only diagnostic script — run it on the Jetson itself after setup to confirm the base environment (Docker, NVIDIA runtime, swap, L4T version) is actually correct, not just assumed to be.

## Notes

These are real setup notes and experiments — they may help someone going through a similar path.
