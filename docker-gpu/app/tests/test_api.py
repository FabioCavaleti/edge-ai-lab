from services import system as system_module


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_system(client, monkeypatch):
    monkeypatch.setattr(system_module, "read_meminfo", lambda: (8000, 3200))
    monkeypatch.setattr(
        system_module,
        "read_thermal_zones",
        lambda: {"cpu-thermal": 45.2, "gpu-thermal": 51.7, "tj-thermal": 48.9},
    )
    monkeypatch.setattr(system_module, "read_uptime", lambda: 12345.6)

    response = client.get("/system")

    assert response.status_code == 200
    assert response.json() == {
        "ram_total_mb": 8000,
        "ram_used_mb": 3200,
        "cpu_temp_c": 45.2,
        "gpu_temp_c": 51.7,
        "tj_temp_c": 48.9,
        "uptime_s": 12345.6,
    }


def test_gpu_check_ok(client):
    response = client.get("/gpu")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["provider"] == "CUDAExecutionProvider"


def test_gpu_check_unavailable(client_gpu_unavailable):
    response = client_gpu_unavailable.get("/gpu")

    assert response.status_code == 503
