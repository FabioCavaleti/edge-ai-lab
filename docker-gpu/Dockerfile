
#---
# Builder image, never shipped, it only exists to create the .venv files, install packages, build code, generate important files, etc.
# With this approach we can generate cleaner images because we can just copy the things we want from the builder.
# ---
FROM nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04 AS builder

# Installing uv. Pinned to match the host's uv version (uv --version) rather than
# :latest, so a container rebuild can't silently pick up a different uv behavior.
COPY --from=ghcr.io/astral-sh/uv:0.11.29 /uv /usr/local/bin/uv

# Use the distro's Python instead of letting uv download its own managed interpreter.
# The venv then symlinks to /usr/bin/python3, which the runtime stage also installs via apt,
# so we only need to copy /app into runtime instead of the whole uv python install dir.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
ENV UV_PYTHON_PREFERENCE=only-system
# Cache mounts (below) live on a different filesystem than the sync target, so uv's
# default hardlink strategy can't span the boundary and just prints warnings. Copying
# is what a cache-mounted uv install is documented to need.
ENV UV_LINK_MODE=copy

WORKDIR /app

# Manifest first: the next layers will be cached until pyproject.toml and uv.lock changes.
# This keeps a relatively heavy layer (dependencies installation) cached no matter how much the code changes.
COPY app/pyproject.toml app/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Now that the depencies are installed, copy the code and build the project.
# This layer will be cached until the code changes.
COPY ./app /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev
RUN uv run python scripts/generate_simple_model.py --output /opt/models/tiny_matmul.onnx

#---
# Runtime image, clean, lightweight image with only the necessary for the app to run.
# ---
FROM nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04 AS runtime

# Install cudnn and python3 (matches the builder's python3, which the venv's interpreter
# symlinks point to) required for running models with CUDA.
RUN apt-get update \
    && apt-get install -y libcudnn9-cuda-13 python3 \
    && rm -rf /var/lib/apt/lists/*

# Copying the files from the builder. It comes with the .venv already installed, so we don't need to install it again.
WORKDIR /app
COPY --from=builder /app /app
COPY --from=builder /opt/models/ /opt/models

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/opt/models/tiny_matmul.onnx

EXPOSE 8000

CMD ["fastapi","run", "main.py", "--host", "0.0.0.0", "--port", "8000" ]

#---
# Dev image, it has the entire uv toolkit, good for development and experimenting, bad for deployment.
# ---
FROM builder AS dev

RUN apt-get update \
    && apt-get install -y --no-install-recommends libcudnn9-cuda-13 curl \
    && rm -rf /var/lib/apt/lists/*

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/opt/models/tiny_matmul.onnx

EXPOSE 8000

CMD ["fastapi", "dev", "main.py", "--host", "0.0.0.0", "--port", "8000"]
