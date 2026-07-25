from services.system import read_meminfo, read_thermal_info, read_uptime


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


def test_read_thermal_info(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    (zone0 / "temp").write_text("45200\n")

    zone1 = tmp_path / "thermal_zone1"
    zone1.mkdir()
    (zone1 / "type").write_text("gpu-thermal\n")
    (zone1 / "temp").write_text("51700\n")

    cpu_temp, gpu_temp = read_thermal_info(base_path=str(tmp_path))

    assert cpu_temp == 45.2
    assert gpu_temp == 51.7


def test_read_thermal_info_ignores_unrelated_zones(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    (zone0 / "temp").write_text("45200\n")

    # cv0/cv1/cv2-style zones: present, but not cpu-thermal/gpu-thermal, so their
    # temp files should never even be read.
    zone1 = tmp_path / "thermal_zone1"
    zone1.mkdir()
    (zone1 / "type").write_text("cv0-thermal\n")

    cpu_temp, gpu_temp = read_thermal_info(base_path=str(tmp_path))

    assert cpu_temp == 45.2
    assert gpu_temp is None


def test_read_thermal_info_missing_temp_file(tmp_path):
    zone0 = tmp_path / "thermal_zone0"
    zone0.mkdir()
    (zone0 / "type").write_text("cpu-thermal\n")
    # no "temp" file written - simulates the real ENODATA case (cv0/cv1/cv2 zones
    # on Jetson have a "type" file but reading "temp" raises OSError).

    cpu_temp, gpu_temp = read_thermal_info(base_path=str(tmp_path))

    assert cpu_temp is None
    assert gpu_temp is None
