
# ---
# Shared base: the CUDA/cuDNN/Python system layer every other stage needs.
# The builder and runtime both extend this stage instead of extending the raw
# CUDA image independently, so cuDNN and python3 are installed exactly once
# and cannot drift out of sync between the two stages.
# The builder does not strictly need cuDNN (it never runs CUDA code, only
# `uv sync` plus a pure-Python model-generation script), but the small extra
# install time in a throwaway stage is worth it to guarantee that the runtime
# and dev stages never disagree on the cuDNN version.
# ---
FROM nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04 AS cuda-base

RUN apt-get update \
    && apt-get install -y --no-install-recommends libcudnn9-cuda-13 python3 \
    && rm -rf /var/lib/apt/lists/*

# ---
# Builder image: never shipped. It exists only to create the .venv files,
# install packages, build code, generate required files, and so on.
# This approach produces cleaner images because only the required artifacts
# are copied from the builder.
# ---
FROM cuda-base AS builder

# Install uv. Pinned to match the host's uv version (`uv --version`) rather
# than `latest`, so a container rebuild cannot silently pick up different uv
# behavior.
COPY --from=ghcr.io/astral-sh/uv:0.11.29 /uv /usr/local/bin/uv

# Use the distro's Python instead of letting uv download its own managed
# interpreter. The venv then symlinks to /usr/bin/python3, which cuda-base
# also installs through apt, so only /app needs to be copied into runtime
# instead of the entire uv Python installation directory.
ENV UV_PYTHON_PREFERENCE=only-system
# The cache mounts below live on a different filesystem from the sync target,
# so uv's default hard-link strategy cannot span the boundary and only prints
# warnings. Copying is what a cache-mounted uv install requires.
ENV UV_LINK_MODE=copy

WORKDIR /app

# Copy the manifest first. The next layers remain cached until
# pyproject.toml or uv.lock changes. This keeps the relatively heavy
# dependency-installation layer cached regardless of source-code changes.
COPY app/pyproject.toml app/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Now that the dependencies are installed, copy the code and build the
# project. This layer remains cached until the code changes.
COPY ./app /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev
RUN uv run python scripts/generate_simple_model.py --output /opt/models/tiny_matmul.onnx

# ---
# Runtime image: a clean image containing only what the application needs.
# cuDNN and python3 come from cuda-base, matching the builder's python3,
# which is where the venv's interpreter symlinks point. Nothing is installed
# independently in this stage.
# ---
FROM cuda-base AS runtime

# Copy the files from the builder. The .venv is already installed, so it does
# not need to be installed again.
WORKDIR /app
COPY --from=builder /app /app
COPY --from=builder /opt/models/ /opt/models

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/opt/models/tiny_matmul.onnx

EXPOSE 8000

CMD ["fastapi","run", "main.py", "--host", "0.0.0.0", "--port", "8000" ]

# ---
# Dev image: it contains the full uv toolchain. This is good for development
# and experimentation, but bad for deployment.
# ---
FROM builder AS dev

# cuDNN already comes from cuda-base through builder; only curl is
# dev-specific.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/opt/models/tiny_matmul.onnx

EXPOSE 8000

CMD ["fastapi", "dev", "main.py", "--host", "0.0.0.0", "--port", "8000"]
