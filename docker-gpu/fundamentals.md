# Docker Fundamentals

Background theory on Docker itself, and on how GPU access actually works on Jetson. This is reference material: concepts that stay true regardless of what's being built. The story of building *this* chapter, with the errors, the fixes and the results, is in [`notes.md`](notes.md).

Sources:
- https://docs.docker.com/
- Book: *Docker Deep Dive*
- [Docker multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker build-cache optimization](https://docs.docker.com/build/cache/optimize/)
- [Docker Compose service/health/restart reference](https://docs.docker.com/reference/compose-file/services/)
- [NVIDIA Jetson Linux R39.2 Developer Guide](https://docs.nvidia.com/jetson/archives/r39.2/DeveloperGuide/index.html)
- [NVIDIA CUDA for Tegra](https://docs.nvidia.com/cuda/pdf/CUDA-For-Tegra-AppNote.pdf)

## What is Docker?

Docker is an open platform for developing, shipping, and running applications. It separates an application from the infrastructure it runs on, so software can be delivered faster and more consistently.

With Docker, an application runs inside an isolated environment called a container. Containers are lightweight: each one carries everything the application needs, so the host's installed tools and versions don't matter. The dependencies travel with the container. Many containers can run on the same host, and because they're isolated, the same image behaves the same way on any host machine.

That reproducibility is why Docker became the standard way to ship software consistently.

## Docker architecture

Docker works in a client-server architecture. The Docker client talks to the Docker daemon (`dockerd`), which does the actual work of building, running, and distributing containers. Client and daemon usually run on the same machine, but a client can talk to a remote daemon too. They communicate over a REST API, either through a Unix socket or a network interface.

Docker Compose is a separate client that defines, configures, and runs multi-container applications from a single file.

A Docker registry is where images are stored and shared. Because images are layered (see below), a registry only needs to push and pull the layers that actually changed, not the whole image. That's what keeps registry updates fast.

### Docker objects

- **Image** — a read-only template with the instructions for creating a container, usually built on top of another image. A Dockerfile defines an image: each instruction creates one layer, and rebuilding after a change only rebuilds the layers from that point forward, not the whole image. Layers are immutable — changing one means creating a new image — and they're stored individually, so two images sharing the same base layer (the same Ubuntu base, say) don't duplicate that layer on disk.
- **Container** — a runnable instance of an image. It can be attached to one or more networks, given storage, or turned into a new image from its current state. Containers are isolated from the host and from each other by default, and how isolated is configurable.
- **Network** — assigns the container an IP address it can use to talk to other containers or the outside world.
- **Multi-stage build** — a technique for defining multiple stages (sets of layers) in one Dockerfile, so *building* something can be separated from what actually *ships*. A C++ application, for example, doesn't need its compiler or build tools in the final image — one stage compiles, a final stage ships only the compiled binary. This chapter's own [`Dockerfile`](Dockerfile) uses exactly this pattern.

Useful commands: `docker init` scaffolds a Dockerfile from an existing project, `docker scout` scans an image for vulnerabilities, `docker ps -s` reports container size on disk.

### Docker Engine

Docker Engine is the client-server application itself: the `dockerd` server, the APIs connecting server and client, and the `docker` CLI client. Together they're everything needed to build, run, and manage containers.

**Storage.** By default, everything a container writes lives in a writable layer on top of the image's read-only layers, and that layer disappears with the container. To persist data independently of the container's lifecycle, a mount is needed:

- **Volume mounts** — persistent storage managed by the Docker daemon.
- **Bind mounts** — a direct link between a host path and a container path. Both host and container can see and modify the same files, which is convenient but gives up isolation.
- **Tmpfs mounts** — data lives in host memory, never touches disk, and disappears when the container dies.

Docker uses storage drivers to manage image layers and the writable container layer. They're optimized for space efficiency, at some cost to write speed compared to a native filesystem. `containerd`'s own image store is the default for recent Docker Engine versions.

**Networking.** Containers can talk to each other and to non-Docker network services. Networking is enabled by default; a container has no visibility into what kind of network it's attached to or whether its peers are containers too. It only sees a network interface with an IP address.

## How containers get GPU access

A container is just a process. By itself it can't see GPU devices like `/dev/nvidia*`, or the driver's user-space libraries. Historically, running a GPU workload in a container meant installing NVIDIA drivers on the host and manually sharing the device with the container, which broke the point of containers: the image ended up needing the *exact* same driver version as the host, tying it to one specific machine instead of being hardware-agnostic.

The **NVIDIA Container Toolkit** solves this without putting the driver inside the image. `nvidia-container-runtime` is a thin shim around `runc` (Docker's default low-level runtime). When a container starts under the NVIDIA runtime, a hook runs before anything else and injects the GPU device nodes, the driver's user-space libraries, and any required binaries straight into the container. The image stays driver-agnostic; the host injects its specific GPU stack the moment the container starts.

The modern, declarative version of this hook is **CDI** (Container Device Interface): a spec file describes exactly what "inject this GPU" means, and any CDI-aware runtime can perform the injection. JetPack 6+ supports it directly (`nvidia-ctk cdi generate`).

In short: the image carries the application plus CUDA-level libraries, and the host carries the driver and the runtime hook bridging the two. The container stays portable across machines with a *compatible* driver. On Jetson, that word carries a lot of weight, which is what the next section is about.

## Why Jetson is different

Jetson isn't x86. Because Jetson is a System on Chip (SoC), the GPU is integrated. It isn't a PCIe device you can swap or reinstall a driver for. The driver is part of the OS image and gets flashed onto the machine together with JetPack/L4T. There's no downloading a driver version to match a container; whatever driver was flashed is the one that's there.

That has real consequences:

- **The mount model changed between JetPack generations.** On JetPack 4/5, Jetson containers were tiny because the runtime mounted almost everything from the host into the container: CUDA, cuDNN, TensorRT, driven by CSV injection files. That made images heavily dependent on the exact host JetPack version.

  JetPack 6 changed the model. The compute stack now lives *inside* the image, either through NVIDIA's `l4t-jetpack`/`l4t-cuda` base images or installed from NVIDIA's arm64 apt repositories, and the host injects only the driver-level Tegra libraries. Images got bigger and far more portable. The container's L4T userspace still has to match the host's BSP major version, though: an r36 container needs an r36 host. "It's containerized so it's reproducible" is only partly true on Jetson.
- **Unified memory.** A Jetson Orin Nano's memory (8GB on this device) is shared between CPU and GPU. There is no separate VRAM. A model's GPU allocation competes directly with the application's heap, the OS, and every other process on the device. `--memory` can limit a container, but it interacts poorly with CUDA's allocator. In practice a Jetson process under memory pressure is killed by the Linux OOM killer, not by a CUDA out-of-memory error.
- **`nvidia-smi` is not the native tool.** On Jetson the built-in one is `tegrastats`, with `jtop` as the common add-on. JetPack 7.x added `nvidia-smi` compatibility, so it does work on this device, but anything written for an older JetPack assumes it isn't there.
- **Power modes change everything — but not by simply scaling every clock together.** `nvpmodel` presets trade performance for power draw and heat, but "higher wattage" doesn't mean "every clock ceiling goes up." On this device (Orin Nano, JetPack 7.2), read directly from `/etc/nvpmodel.conf` and the live `cpufreq`/`devfreq` tables rather than assumed:

  | Mode | CPU cores online | CPU max clock | GPU max clock | Memory (EMC) max clock |
  |------|:---:|---:|---:|---:|
  | 15W | 6/6 | 1.4976 GHz | 612 MHz | 2133 MHz |
  | 25W | 6/6 | **1.344 GHz** | 918 MHz | 3199 MHz |
  | MAXN_SUPER | 6/6 | 1.728 GHz (uncapped — hardware max) | 1020 MHz (uncapped — hardware max) | uncapped |

  All three modes leave all 6 CPU cores online, and power-gate the same GPU compute units (`FBP_PG_MASK`/`TPC_PG_MASK` are identical across modes). Core *count* never changes here, only clock ceilings.

  The detail that matters most for a workload dominated by CPU-side dispatch rather than raw GPU compute: **25W's CPU clock ceiling is lower than 15W's**, despite its higher GPU and memory ceilings. A mode named for higher power draw isn't higher on every axis. See `results/README.md` for where this shows up in this chapter's benchmark.
- **Base image guidance keeps shifting with JetPack itself.** JetPack 6 has proper `l4t-jetpack`/`l4t-cuda` base images. For JetPack 7, NVIDIA stopped publishing those and now recommends generic arm64 CUDA images instead of Jetson-specific ones. That looks like NVIDIA moving the Jetson ecosystem toward the same portable image model used everywhere else, rather than keeping it a special case. [ADR-0002](../docs/adr/0002-docker-base-image.md) covers what that meant for this chapter's base image. This [NVIDIA forum thread](https://forums.developer.nvidia.com/t/cuda-13-2-1-runtime-image-cant-run-on-r39-2-sample-rootfs-for-orin-nano/372683) covers the R39.2/CUDA 13.2.1 panic other people are hitting.
