# Commands Reference

Terse, copy-pasteable commands used across this repo, grouped by topic. Kept
here at the repo root — not split per chapter — because most of this is
general Jetson/Docker diagnostics, useful regardless of which chapter you're
working in. Narrative explanations (what problem a command solved, why it
was needed) live in each chapter's own `notes.md`, not here.

## Networking

```bash
# SSH into Jetson via USB-C device-mode (default IP)
ssh <user>@192.168.55.1

# Show device IP addresses
hostname -I

# List available Wi-Fi networks
nmcli device wifi list

# Connect to a Wi-Fi network
nmcli device wifi connect <ssid> password <password>
```

## GitHub SSH

```bash
# Generate SSH key
ssh-keygen -t ed25519 -C "your_email@example.com"

# Start SSH agent and add key
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519

# Print public key to add to GitHub
cat ~/.ssh/id_ed25519.pub
```

## System and device info

```bash
# Jetson model, L4T/JetPack version, kernel
cat /proc/device-tree/model
cat /etc/nv_tegra_release
uname -r

# Current nvpmodel power mode preset
sudo nvpmodel -q

# Same as -q, with full per-parameter detail (clock limits, CPU online mask,
# etc.) - useful when picking two modes to compare for a benchmark
sudo nvpmodel -q --verbose

# Get current nvpmodel power mode preset details
grep -E "POWER_MODEL ID|POWER_MODEL NAME" /etc/nvpmodel.conf

# Set nvpmodel power mode to a specific preset by ID
sudo nvpmodel -m <mode_id>

# JetPack package metadata
apt-cache show nvidia-jetpack

# Show current default systemd boot target
systemctl get-default
```

## Memory, swap, and thermal

```bash
# Current memory and swap usage
free -h

# Active swap devices
swapon --show

# Raw memory info (what free -h summarizes)
cat /proc/meminfo

# Thermal zones - which zone is cpu/gpu/etc is board-specific, check `type`
# first, then read the matching zone's `temp` (millidegrees C)
cat /sys/class/thermal/thermal_zone*/type
cat /sys/class/thermal/thermal_zone*/temp

# Live resource usage (RAM, CPU, GPU, thermals, power) in one view
tegrastats

# Create and enable a swap file (change size as needed)
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Resize an existing swap file
sudo swapoff /swapfile
sudo rm /swapfile
sudo fallocate -l 16G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

To make a swap file persistent, append to `/etc/fstab`:

```
/swapfile none swap sw,pri=10 0 0
```

## Headless mode (disable desktop GUI)

```bash
# Switch to headless mode (takes effect after reboot)
sudo systemctl set-default multi-user.target
sudo reboot

# Switch back to graphical mode
sudo systemctl set-default graphical.target
sudo reboot

# Switch to headless immediately (requires SSH already working)
sudo systemctl isolate multi-user.target

# Re-enable camera daemon if disabled after switching targets
sudo systemctl enable --now nvargus-daemon
```

## Docker and the NVIDIA container runtime

```bash
# Install Docker and NVIDIA container support
sudo apt update
sudo apt install -y nvidia-container curl jq
curl -fsSL https://get.docker.com | sh
sudo systemctl --now enable docker
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl daemon-reload && sudo systemctl restart docker

# Set NVIDIA runtime as Docker's default
sudo sh -c 'test -f /etc/docker/daemon.json || echo "{}" > /etc/docker/daemon.json'
sudo jq '. + {"default-runtime": "nvidia"}' /etc/docker/daemon.json | \
  sudo tee /etc/docker/daemon.json.tmp > /dev/null && \
  sudo mv /etc/docker/daemon.json.tmp /etc/docker/daemon.json
sudo systemctl daemon-reload && sudo systemctl restart docker

# Allow current user to run Docker without sudo
sudo usermod -aG docker "$USER"
newgrp docker

# Verify runtime configuration (filtered)
docker info | grep -E "Runtimes|Default Runtime"

# Plain `docker info`, unfiltered - the runtime/default-runtime lines above
# plus storage driver, root dir, and the rest of the daemon report
docker info

# Troubleshoot: check daemon.json for invalid keys
sudo dockerd --validate --config-file /etc/docker/daemon.json

# Troubleshoot: reset failed state after too many restarts
sudo systemctl reset-failed docker.service
sudo systemctl start docker.service

# GPU-container diagnostics
ls /dev/nvidia*                                                # device nodes the runtime can inject
ls /etc/nvidia-container-runtime/host-files-for-container.d/   # CSV files listing what the runtime injects into containers
nvidia-container-cli info                                      # doesn't work reliably on Jetson - listed for completeness, not because it's useful here
```

## Tailscale

```bash
# Install
curl -fsSL https://tailscale.com/install.sh | sh

# Authenticate and join your Tailscale network
sudo tailscale up

# Show connected devices and status
tailscale status

# Show this device's Tailscale IP
tailscale ip

# SSH into the Jetson from another machine on the tailnet
ssh <user>@<tailscale-ip>
ssh <user>@<hostname>          # if MagicDNS is enabled

# Disconnect (keeps the daemon running, just leaves the network)
sudo tailscale down

# Re-authenticate (e.g. after key expiry)
sudo tailscale up --force-reauth
```

## AI Skills (Jetson)

```bash
# Install Jetson device skills (run on the Jetson)
git clone https://github.com/NVIDIA-AI-IOT/jetson-device-skills.git
cd jetson-device-skills
bash ./install.sh

# Install BSP skills (run on the host machine)
git clone https://github.com/NVIDIA-AI-IOT/jetson-bsp-skills.git
cd jetson-bsp-skills
bash ./setup.sh --workspace <workspace_path>

# Run memory audit (before/after changes)
bash ~/.claude/skills/jetson-memory-audit/scripts/audit.sh --human > audit_before.txt

# Generate headless-mode plan
bash ~/.claude/skills/jetson-headless-mode/scripts/plan.sh --audit audit_before.txt --human > plan.json

# Apply headless-mode plan (dry-run by default, add --apply to execute)
bash ~/.claude/skills/jetson-headless-mode/scripts/apply.sh --plan plan.json
bash ~/.claude/skills/jetson-headless-mode/scripts/apply.sh --plan plan.json --apply
```
