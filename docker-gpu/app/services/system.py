import glob
from pathlib import Path

from core.config import settings


def read_meminfo(path: str = "/proc/meminfo") -> tuple[int, int]:
    info: dict[str, int] = {}
    with open(path) as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0])
        return info["MemTotal"] // 1024, (
            info["MemTotal"] - info["MemAvailable"]
        ) // 1024


# Shared by the /system route and the benchmark's TelemetrySampler, so both
# read exactly the same zones from one definition instead of drifting apart.
# tj-thermal (junction temperature) is the one the SoC's thermal governor
# actually throttles on - see notes.md for why it's worth exposing, not just
# cpu-thermal/gpu-thermal.
ZONES = ("cpu-thermal", "gpu-thermal", "tj-thermal")


def read_thermal_zones(
    wanted: tuple[str, ...] = ZONES,
    base_path: str = settings.thermal_zone_path,
) -> dict[str, float | None]:
    """Read the named thermal zones, in degrees C.

    Zones that exist but have no live sensor behind them come back as None
    rather than failing the whole read - cv0/cv1/cv2 on this board have a
    `type` file but raise OSError: [Errno 61] on `temp`. `type` is guarded
    too: an unreadable zone directory shouldn't take down a caller that
    wanted a different zone.
    """
    temps: dict[str, float | None] = dict.fromkeys(wanted)
    for zone_dir in glob.glob(f"{base_path}/thermal_zone*"):
        zone = Path(zone_dir)
        try:
            zone_type = (zone / "type").read_text().strip()
        except OSError:
            continue
        if zone_type not in temps:
            continue
        try:
            temps[zone_type] = int((zone / "temp").read_text().strip()) / 1000
        except OSError:
            continue
    return temps


def read_uptime(path: str = "/proc/uptime") -> float:
    with open(path) as f:
        uptime_seconds, _ = f.read().split()
    return float(uptime_seconds)
