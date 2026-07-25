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


def read_thermal_info(
    base_path: str = settings.thermal_zone_path,
) -> tuple[float | None, float | None]:
    temps: dict[str, float | None] = {"cpu-thermal": None, "gpu-thermal": None}
    for zone_dir in glob.glob(f"{base_path}/thermal_zone*"):
        zone = Path(zone_dir)
        zone_type = (zone / "type").read_text().strip()
        if zone_type not in temps:
            continue
        try:
            temp = int((zone / "temp").read_text().strip()) / 1000
        except OSError:
            continue
        temps[zone_type] = temp

    return temps["cpu-thermal"], temps["gpu-thermal"]


def read_uptime(path: str = "/proc/uptime") -> float:
    with open(path) as f:
        uptime_seconds, _ = f.read().split()
    return float(uptime_seconds)
