IMAGE := docker-gpu

.PHONY: runtime dev all test up verify clean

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

test: dev
	docker run --gpus all --rm --entrypoint pytest $(IMAGE):dev tests

up:
	docker compose up

verify: runtime
	docker run --gpus all --rm --entrypoint readlink $(IMAGE):runtime -f /app/.venv/bin/python
	docker run --gpus all --rm --entrypoint python $(IMAGE):runtime --version
	docker run --gpus all --rm --entrypoint python $(IMAGE):runtime -c "import onnxruntime; print(onnxruntime.__version__)"

# Destructive: removes the local docker-gpu:runtime/:dev images and any
# containers created from them. Nothing outside this chapter is touched.
clean:
	-docker ps -aq --filter "ancestor=$(IMAGE):runtime" --filter "ancestor=$(IMAGE):dev" | xargs -r docker rm -f
	-docker image rm \
		$(IMAGE):runtime \
		$(IMAGE):dev
