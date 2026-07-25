import pytest
from fastapi.testclient import TestClient
from services.gpu import GpuNotAvailable

import main


class FakeGpuChecker:
    def __init__(self, fail: bool = False):
        self._fail = fail

    def warmup(self):
        pass

    def check(self):
        if self._fail:
            raise GpuNotAvailable("CUDA EP not active - running on CPU fallback")
        return {
            "provider": "CUDAExecutionProvider",
            "op_latency_ms": 0.42,
            "status": "ok",
        }

    def close(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "GpuChecker", lambda: FakeGpuChecker())
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def client_gpu_unavailable(monkeypatch):
    monkeypatch.setattr(main, "GpuChecker", lambda: FakeGpuChecker(fail=True))
    with TestClient(main.app) as test_client:
        yield test_client
