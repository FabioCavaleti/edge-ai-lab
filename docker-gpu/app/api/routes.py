import schemas
from core.config import settings
from fastapi import APIRouter, HTTPException, Request
from services import system
from services.gpu import GpuNotAvailable

router = APIRouter()


@router.get("/health", response_model=schemas.HealthResponse)
async def health():
    return schemas.HealthResponse(status="ok", version=settings.version)


@router.get("/system", response_model=schemas.SystemResponse)
def system_info():
    total, used = system.read_meminfo()
    cpu_temp, gpu_temp = system.read_thermal_info()
    uptime = system.read_uptime()

    return schemas.SystemResponse(
        ram_total_mb=total,
        ram_used_mb=used,
        cpu_temp_c=cpu_temp,
        gpu_temp_c=gpu_temp,
        uptime_s=uptime,
    )


@router.get("/gpu", response_model=schemas.GpuCheckResponse)
def gpu_check(request: Request):
    try:
        return request.app.state.gpu.check()
    except GpuNotAvailable as e:
        raise HTTPException(status_code=503, detail=str(e))
