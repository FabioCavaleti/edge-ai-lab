from contextlib import asynccontextmanager

from api.routes import router
from core.config import settings
from fastapi import FastAPI
from services.gpu import GpuChecker


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create heavy sources once, fail fast if broken.
    app.state.gpu = GpuChecker()
    # Dealing with lazy initialization for CUDA / ORT
    app.state.gpu.warmup()
    yield
    # Shutdown: release cleanly app.state.gpu.close()
    app.state.gpu.close()


app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)

app.include_router(router)
