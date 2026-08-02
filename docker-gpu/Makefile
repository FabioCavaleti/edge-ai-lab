IMAGE := docker-gpu

# Queried once per `make` invocation, at the moment of the run - not typed by
# hand - so a benchmark result can never be labeled with a power mode that
# wasn't actually active. Set the real mode first with `sudo nvpmodel -m <id>`.
# nvpmodel is host-only: it can't run inside the container, so both targets
# below pass this same value to benchmark.py's --power-mode flag rather than
# letting the container try (and fail) to query it itself.
POWER_MODE := $(shell nvpmodel -q 2>/dev/null | head -1 | cut -d: -f2 | tr -d ' ')

# `git status --porcelain` rather than `git diff --quiet`: it catches untracked
# files too, which is the case that actually bit the first result set -
# benchmark.py itself was untracked when those numbers were recorded.
REVISION := $(shell R=$$(git rev-parse --short HEAD); \
	test -z "$$(git status --porcelain -- $(CURDIR))" || R="$$R-dirty"; echo $$R)

# Recursive (=) not simple (:=): evaluated after the `runtime` prerequisite
# has built, so container runs record the image they actually ran.
IMAGE_ID = $(shell docker image inspect --format '{{.Id}}' $(IMAGE):runtime 2>/dev/null)

BENCH_REPS ?= 10

.PHONY: runtime dev all test up verify bench-native bench-container bench-sweep clean

runtime:
	docker build \
		--target runtime \
		-t $(IMAGE):runtime \
		.

dev:
	docker build \
		--target dev \
		-t $(IMAGE):dev \
		.

all: runtime dev

# No --gpus all: these tests mock the GPU (FakeGpuChecker in conftest.py), so
# requiring real GPU access here would be false coupling.
test: dev
	docker run --rm --entrypoint pytest $(IMAGE):dev tests

up:
	docker compose up

verify: runtime
	docker run --gpus all --rm --entrypoint readlink $(IMAGE):runtime -f /app/.venv/bin/python
	docker run --gpus all --rm --entrypoint python $(IMAGE):runtime --version
	docker run --gpus all --rm --entrypoint python $(IMAGE):runtime -c "import onnxruntime; print(onnxruntime.__version__)"

bench-native:
	cd app && uv run python -m scripts.benchmark \
		--env native --power-mode $(POWER_MODE) \
		--revision $(REVISION) --output-dir ../results/raw

bench-container: runtime
	docker run --rm --gpus all -e NVIDIA_DISABLE_REQUIRE=1 \
		--user $(shell id -u):$(shell id -g) \
		-v $(CURDIR)/results:/results \
		--entrypoint python $(IMAGE):runtime -m scripts.benchmark \
		--env container --power-mode $(POWER_MODE) \
		--revision $(REVISION) --image-tag $(IMAGE):runtime \
		--image-id $(IMAGE_ID) --output-dir /results/raw

# Interleaves native and container runs at the CURRENTLY ACTIVE power mode -
# alternating rather than running all-native-then-all-container so thermal
# drift and any background-load trend hit both arms roughly equally instead
# of loading entirely onto the env comparison.
# Does not change the power mode: set it with `sudo nvpmodel -m <id>` first,
# confirm with `nvpmodel -q`, then run this once per mode.
bench-sweep: runtime
	@echo "sweep: $(BENCH_REPS) reps/env at power mode $(POWER_MODE), revision $(REVISION)"
	@for i in $$(seq 1 $(BENCH_REPS)); do \
		echo "--- rep $$i/$(BENCH_REPS) ---"; \
		$(MAKE) bench-native || exit 1; \
		$(MAKE) bench-container || exit 1; \
	done

# Destructive: removes the local docker-gpu:runtime/:dev images and any
# containers created from them. Nothing outside this chapter is touched.
clean:
	-docker ps -aq --filter "ancestor=$(IMAGE):runtime" --filter "ancestor=$(IMAGE):dev" | xargs -r docker rm -f
	-docker image rm \
		$(IMAGE):runtime \
		$(IMAGE):dev
