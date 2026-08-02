# Setup — Flashing, First Access, and a Reproducible Base Environment

## What this covers

Turning a fresh Jetson Orin Nano into a reproducible base for every later chapter: NVMe installation and flashing, first SSH access, GitHub SSH, Docker plus the NVIDIA container runtime, headless mode for resource savings, swap, and remote access over Tailscale.

## Why it matters for Edge AI

Every later chapter in this repo assumes a working Docker + NVIDIA runtime stack and a device you can actually reach, monitor, and recover. Getting that foundation right — and writing down exactly how, not just that it works — is what makes later chapters reproducible by someone else instead of "worked on my machine."

## How to use this chapter

- [`notes.md`](notes.md) — the narrative log: what happened, what broke, what fixed it, in the order it actually happened. Not cleaned up into a tutorial.
- [`../commands.md`](../commands.md) — shared, repo-wide command reference.
- [`scripts/verify-setup.sh`](scripts/verify-setup.sh) — read-only diagnostic script. Never makes system changes.

## How to validate this chapter worked

Run the verification script directly on the Jetson (not from the host machine):

```bash
bash setup/scripts/verify-setup.sh
```

Expect it to report: Docker installed and active, `Default Runtime: nvidia`, swap active, and the correct L4T/JetPack version for this device.

## What can go wrong

- NVMe not detected during flashing — see the hardware section in `notes.md` for what actually fixed it here.
- `nvidia-ctk runtime configure` silently not taking effect until Docker is fully restarted, not just reloaded.
- Switching to headless mode before confirming SSH access works — this can close your only session with no GUI left to recover it from.
- Jetson devices may already have ZRAM-based swap active; adding an NVMe swap file on top is meant as an additional safety net, not a replacement.

## Trade-offs

- Flashing through NVIDIA SDK Manager (used here) is more straightforward than flashing from WSL, but it's a Windows-host-adjacent workflow — native Linux flashing is more common elsewhere in the Jetson community.
- SSD-backed swap is a safety net against OOM crashes, not a performance optimization. Heavy swapping during inference is a sign to reduce memory pressure, not something swap fixes.
