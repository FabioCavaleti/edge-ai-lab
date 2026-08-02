# app/

The FastAPI service itself — a standalone `uv` project (with its own `pyproject.toml`/`uv.lock`, not a workspace member of the repo root; see `../notes.md` for why). Chapter-level documentation, architecture, and results live in `../README.md`; this file only explains how to run things directly from here.

## Setup

```bash
uv sync
```

This project is not platform-independent: `onnxruntime-gpu` is pinned to a CPython 3.12, Linux ARM64 wheel (see [ADR-0003](../../docs/adr/0003-gpu-inference-stack.md)), so `uv sync` only succeeds on a matching host — a Jetson, or another Linux ARM64 machine with CPython 3.12.

## Run locally (no Docker)

This needs a real CUDA/cuDNN-capable host. A bare Jetson host does not have this by default — install the packages in [`../host-requirements.txt`](../host-requirements.txt) first (see `../notes.md` for how I found this out).

```bash
uv run python scripts/generate_simple_model.py --output models/tiny_matmul.onnx
MODEL_PATH=models/tiny_matmul.onnx uv run fastapi dev main.py --host 0.0.0.0 --port 8000
```

## Tests

GPU/CUDA is mocked in the test suite (`FakeGpuChecker` in `tests/conftest.py`) — these tests exercise the API and lifecycle logic without touching CUDA, so they'd run without GPU access if the environment above could be installed on a non-ARM64 machine. The real CUDA path is validated only by actually running the container.

```bash
uv run pytest tests
```

## Benchmark

```bash
uv run python -m scripts.benchmark --env native --power-mode <15W|25W|MAXN_SUPER> \
  --revision $(git rev-parse --short HEAD) --output-dir ../results/raw
```

This is normally run via `make bench-native`/`make bench-container`/`make bench-sweep` from `docker-gpu/`, which also handle power-mode detection and revision/image metadata — see `../results/README.md`.
