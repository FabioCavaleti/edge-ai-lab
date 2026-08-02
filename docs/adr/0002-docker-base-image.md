# ADR-0002: Docker Base Image

**Status:** Accepted
**Date:** 2026-07-19
**Chapter:** docker-gpu

## Context

Since I am using JetPack 7.2, I need to choose a Docker base image to use as the environment for my experiments. From my research, I found that NVIDIA is not developing `l4t-base`/`l4t-jetpack` images for BSP R39.x. It moved to official NVIDIA images with ARM64 support instead of developing images for each JetPack version. I prefer official NVIDIA images and lightweight images, but sometimes I will use images with a complete environment for simplicity, such as PyTorch images. More information about my experiments can be found in [docker-gpu/notes.md](../../docker-gpu/notes.md).

## Options considered

I started by considering NVIDIA's `l4t-base`/`l4t-jetpack` images. However, I verified that there are no official images for BSP R39.x; the most recent ones are still for BSP R36.x. After that, I found that NVIDIA recommends using official NVIDIA images with ARM64 support. Based on the system selected in ADR-0001—BSP R39.2.0 with CUDA 13.2 and Ubuntu 24.04—the recommended image is `nvcr.io/nvidia/cuda:13.2.1-runtime-ubuntu24.04`. However, I then found that the NVIDIA Container Toolkit currently has a compatibility error with this image. As a workaround, NVIDIA recommends using `nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04`.

Same panic, same root cause, confirmed on the [NVIDIA developer forum](https://forums.developer.nvidia.com/t/cuda-13-2-1-runtime-image-cant-run-on-r39-2-sample-rootfs-for-orin-nano/372683): this is a current, shared R39.2 problem, not something specific to this device.

1. **`nvcr.io/nvidia/l4t-base`** — NVIDIA did not create `l4t-base` images for JetPack 7.2.
2. **`nvcr.io/nvidia/cuda:13.2.1-runtime-ubuntu24.04`** — Although this is the exact version for my system, it currently has a compatibility error that causes the NVIDIA Container Toolkit to panic. Therefore, I cannot use this image either.
3. **`nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04`** — This is the image NVIDIA recommends as a workaround for the problem the NVIDIA Container Toolkit is facing. As a downside, it is not plug-and-play either. It fails to receive the driver version from the system, so it requires either `--gpus all` or `-e NVIDIA_DISABLE_REQUIRE=1` to work properly.

_(Note added 2026-07-31, after reviewing current NVIDIA guidance for this exact R39.2 situation: "fails to receive the driver version" is not the real mechanism, and `--gpus all` / `NVIDIA_DISABLE_REQUIRE=1` are not interchangeable. See the corrected explanation under Consequences below.)_

## Decision

Based on the constraints and problems I faced, I am moving forward with `nvcr.io/nvidia/cuda:13.3.0-runtime-ubuntu24.04`. It was not a matter of choosing the best option after weighing the pros and cons; this is the version that worked. I may use framework images (e.g., `nvcr.io/nvidia/pytorch`) for experiments and prototyping, but never as the final stage of a shipped service.

## Consequences

**Gains:**

- A lightweight Docker environment with compatible GPU support.

**Costs / risks accepted:**

- An accepted risk is that I am running a container with a newer CUDA version (13.3.0) than the one installed on the host (13.2). NVIDIA states the container's CUDA version does not need to match JetPack's, so this is a smaller risk than it first looked — but it is still an accepted mismatch, not a matched pair.
- Two separate mechanisms are involved, not one: `--gpus all` (`gpus: all` in Compose) controls which GPU devices the container is given access to; `NVIDIA_DISABLE_REQUIRE=1` skips the image's `NVIDIA_REQUIRE_CUDA` driver-version constraint check. This image needs the latter — its allowed-driver list does not (yet) include this device's driver family, so the check rejects a driver that is otherwise fine, and disabling the check is a temporary bypass of that compatibility guard, not a missing-value problem. Milestone-3 testing on this device confirmed which one is load-bearing: removing `gpus: all` alone changed nothing (this host's Docker daemon already defaults to the `nvidia` runtime), while removing `NVIDIA_DISABLE_REQUIRE` reproduced the original panic.
- Depends on a workaround until the image's allowed-driver metadata is updated upstream.
- cuDNN is not part of this base image and has to be installed separately (see `notes.md`).

**Revisit when:**
Revisit when NVIDIA updates the image's allowed-driver list to cover this device's driver family (removing the need for `NVIDIA_DISABLE_REQUIRE`), or when NVIDIA publishes official R39-targeted images or new base-image guidance for JetPack 7.
