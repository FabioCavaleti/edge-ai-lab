# Setup — Flashing, First Access, and a Reproducible Base Environment

## What this covers

Turning a fresh Jetson Orin Nano into a reproducible base for every later chapter: NVMe installation and flashing, first SSH access, GitHub SSH, Docker plus the NVIDIA container runtime, headless mode for resource savings, swap, and remote access over Tailscale.

## Why it matters for Edge AI

Every later chapter assumes a working Docker + NVIDIA runtime stack, and a device you can reach, monitor, and recover. So I wrote down exactly how I got there, not just that it works. That's the difference between a chapter someone else can reproduce and one that only worked on my machine.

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

- NVMe not detected during flashing. The hardware section in `notes.md` has what fixed it for me.
- `nvidia-ctk runtime configure` not taking effect until Docker is fully restarted, not just reloaded.
- Switching to headless mode before confirming SSH works. This can close your only session, with no GUI left to recover from.
- Jetson devices may already have ZRAM swap active. An NVMe swap file on top is an extra safety net, not a replacement.

## Trade-offs

- I flashed through NVIDIA SDK Manager, which is more straightforward than flashing from WSL. It is a Windows-adjacent workflow though, and native Linux flashing is more common in the Jetson community.
- SSD-backed swap is a safety net against OOM crashes, not a performance optimization. Heavy swapping during inference means you should reduce memory pressure. Swap doesn't fix it.
