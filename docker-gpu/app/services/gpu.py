import time

import numpy as np
import onnxruntime as ort
from core.config import settings
from onnxruntime.capi.onnxruntime_pybind11_state import (
    EPFail,
    Fail,
    InvalidArgument,
    RuntimeException,
)


class GpuNotAvailable(Exception): ...


# Exceptions onnxruntime can raise from Session.run() itself (not the broader set it
# can raise at model-load time in __init__, which is handled separately there).
# onnxruntime doesn't expose one common base for these - each inherits directly from
# Exception - so this has to be an explicit tuple rather than a single class.
_INFERENCE_FAILURES = (Fail, RuntimeException, EPFail, InvalidArgument)


class GpuChecker:
    def __init__(self):
        # a 1-MatMul ONNX model generated once and shipped with the image
        self.session = ort.InferenceSession(
            settings.model_path, providers=["CUDAExecutionProvider"]
        )
        if "CUDAExecutionProvider" not in self.session.get_providers():
            raise GpuNotAvailable("CUDA EP not active - running on CPU fallback")
        self.x = np.random.rand(1, 256, 256).astype(np.float32)

    def warmup(self):
        self.check()

    def check(self):
        t0 = time.perf_counter()
        try:
            self.session.run(None, {"input": self.x})
        except _INFERENCE_FAILURES as e:
            # Startup vs. post-startup behave differently on purpose: during warmup()
            # this still propagates out of lifespan uncaught and crashes the process
            # (fail-fast, same as before). Post-startup, routes.py catches exactly
            # this type and turns it into a 503 instead of a bare 500.
            raise GpuNotAvailable(f"GPU inference failed: {e}") from e
        ms = (time.perf_counter() - t0) * 1000
        return {
            "provider": "CUDAExecutionProvider",
            "op_latency_ms": round(ms, 3),
            "status": "ok",
        }

    def close(self):
        # Note: This isn't the best way to close the gpu, this approach won't returning the cached gpu memory to CUDA instantly
        # But since we are running it at the end of the application, it isn't a problem because CUDA will reclaims everything after the process exits.
        self.session = None
