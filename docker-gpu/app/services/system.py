import glob
from pathlib import Path


def read_meminfo() -> tuple[int, int]:
    info: dict[str, int] = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":", 1)
            info[k] = int(v.strip().split()[0])
        return info["MemTotal"] // 1024, (
            info["MemTotal"] - info["MemAvailable"]
        ) // 1024


def read_thermal_info() -> tuple[float | None, float | None]:
    temps: dict[str, float | None] = {"cpu-thermal": None, "gpu-thermal": None}
    for zone_dir in glob.glob("/sys/class/thermal/thermal_zone*"):
        zone = Path(zone_dir)
        zone_type = (zone / "type").read_text().strip()
        if zone_type not in temps:
            continue
        temp = int((zone / "temp").read_text().strip()) / 1000
        temps[zone_type] = temp

    return temps["cpu-thermal"], temps["gpu-thermal"]


def read_uptime() -> float:
    with open("/proc/uptime") as f:
        uptime_seconds, _ = f.read().split()
    return float(uptime_seconds)
