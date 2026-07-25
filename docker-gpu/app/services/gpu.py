import time

import numpy as np
import onnxruntime as ort
from core.config import settings


class GpuNotAvailable(Exception): ...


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
        self.session.run(None, {"input": self.x})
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
