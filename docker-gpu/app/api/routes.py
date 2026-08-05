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
    temps = system.read_thermal_zones()
    uptime = system.read_uptime()

    return schemas.SystemResponse(
        ram_total_mb=total,
        ram_used_mb=used,
        cpu_temp_c=temps["cpu-thermal"],
        gpu_temp_c=temps["gpu-thermal"],
        tj_temp_c=temps["tj-thermal"],
        uptime_s=uptime,
    )


@router.get("/gpu", response_model=schemas.GpuCheckResponse)
def gpu_check(request: Request):
    try:
        return request.app.state.gpu.check()
    except GpuNotAvailable as e:
        raise HTTPException(status_code=503, detail=str(e))
