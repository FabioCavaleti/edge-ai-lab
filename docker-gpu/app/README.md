# app/

The FastAPI service itself. It's a standalone `uv` project with its own `pyproject.toml` and `uv.lock`, deliberately not a workspace member of the repo root (see `../notes.md` for why). Chapter documentation, architecture, and results are in `../README.md`. This file only covers running things directly from here.

## Setup

```bash
uv sync
```

This project is not platform-independent. `onnxruntime-gpu` is pinned to a CPython 3.12, Linux ARM64 wheel (see [ADR-0003](../../docs/adr/0003-gpu-inference-stack.md)), so `uv sync` only succeeds on a matching host: a Jetson, or another Linux ARM64 machine with CPython 3.12.

## Run locally (no Docker)

This needs a real CUDA/cuDNN-capable host. A bare Jetson doesn't have that by default, so install the packages in [`../host-requirements.txt`](../host-requirements.txt) first. `../notes.md` has the story of how I found that out.

```bash
uv run python scripts/generate_simple_model.py --output models/tiny_matmul.onnx
MODEL_PATH=models/tiny_matmul.onnx uv run fastapi dev main.py --host 0.0.0.0 --port 8000
```

## Tests

GPU and CUDA are mocked in the test suite, through `FakeGpuChecker` in `tests/conftest.py`. The tests exercise the API and lifecycle logic without touching CUDA, so they'd run without GPU access if the environment above could be installed on a non-ARM64 machine. The real CUDA path is only validated by running the container.

```bash
uv run pytest tests
```

## Benchmark

```bash
uv run python -m scripts.benchmark --env native --power-mode <15W|25W|MAXN_SUPER> \
  --output-dir ../results/raw
```

I normally run this through `make bench-native`, `make bench-container` or `make bench-sweep` from `docker-gpu/`, which also handle power-mode detection and image metadata. See `../results/README.md`.
