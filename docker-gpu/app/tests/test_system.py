from services.system import read_meminfo, read_thermal_zones, read_uptime


def test_read_meminfo(tmp_path):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal:        8000000 kB\nMemAvailable:    3000000 kB\n")

    total_mb, used_mb = read_meminfo(path=str(meminfo))

    assert total_mb == 8000000 // 1024
    assert used_mb == (8000000 - 3000000) // 1024


def test_read_uptime(tmp_path):
    uptime_file = tmp_path / "uptime"
    uptime_file.write_text("362981.34 362870.12\n")

    uptime = read_uptime(path=str(uptime_file))

    assert uptime == 362981.34


def test_read_thermal_zones(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    (zone0 / "temp").write_text("45200\n")

    zone1 = tmp_path / "thermal_zone1"
    zone1.mkdir()
    (zone1 / "type").write_text("gpu-thermal\n")
    (zone1 / "temp").write_text("51700\n")

    zone2 = tmp_path / "thermal_zone2"
    zone2.mkdir()
    (zone2 / "type").write_text("tj-thermal\n")
    (zone2 / "temp").write_text("48900\n")

    temps = read_thermal_zones(base_path=str(tmp_path))

    assert temps == {"cpu-thermal": 45.2, "gpu-thermal": 51.7, "tj-thermal": 48.9}


def test_read_thermal_zones_ignores_unrelated_zones(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    (zone0 / "temp").write_text("45200\n")

    # cv0/cv1/cv2-style zones: present, but not in `wanted`, so their temp
    # files should never even be read.
    zone1 = tmp_path / "thermal_zone1"
    zone1.mkdir()
    (zone1 / "type").write_text("cv0-thermal\n")

    temps = read_thermal_zones(wanted=("cpu-thermal", "gpu-thermal"), base_path=str(tmp_path))

    assert temps == {"cpu-thermal": 45.2, "gpu-thermal": None}


def test_read_thermal_zones_missing_temp_file(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    # no "temp" file written - simulates the real ENODATA case (cv0/cv1/cv2 zones
    # on Jetson have a "type" file but reading "temp" raises OSError).

    temps = read_thermal_zones(wanted=("cpu-thermal", "gpu-thermal"), base_path=str(tmp_path))

    assert temps == {"cpu-thermal": None, "gpu-thermal": None}


def test_read_thermal_zones_unreadable_type_file(tmp_path):
    # zone0 has no "type" file at all - an unreadable/missing type shouldn't
    # crash the whole read, just get skipped, leaving other zones intact.
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()

    zone1 = tmp_path / "thermal_zone1"
    zone1.mkdir()
    (zone1 / "type").write_text("gpu-thermal\n")
    (zone1 / "temp").write_text("51700\n")

    temps = read_thermal_zones(wanted=("cpu-thermal", "gpu-thermal"), base_path=str(tmp_path))

    assert temps == {"cpu-thermal": None, "gpu-thermal": 51.7}
