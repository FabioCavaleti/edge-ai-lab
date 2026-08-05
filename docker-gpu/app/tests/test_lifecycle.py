import pytest
from fastapi.testclient import TestClient

import main
from services.gpu import GpuNotAvailable


def test_startup_fails_when_gpu_checker_construction_raises(monkeypatch):
    def broken_gpu_checker():
        raise GpuNotAvailable("CUDA EP not active - running on CPU fallback")

    monkeypatch.setattr(main, "GpuChecker", broken_gpu_checker)

    with pytest.raises(GpuNotAvailable):
        with TestClient(main.app):
            pass


def test_close_is_called_on_shutdown(monkeypatch):
    closed = []

    class TrackingGpuChecker:
        def warmup(self):
            pass

        def check(self):
            return {
                "provider": "CUDAExecutionProvider",
                "op_latency_ms": 0.1,
                "status": "ok",
            }

        def close(self):
            closed.append(True)

    monkeypatch.setattr(main, "GpuChecker", lambda: TrackingGpuChecker())

    with TestClient(main.app):
        assert closed == []  # not shut down yet, still inside the context

    assert closed == [True]  # close() ran once the context exited
