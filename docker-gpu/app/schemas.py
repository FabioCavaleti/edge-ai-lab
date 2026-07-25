from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str


class SystemResponse(BaseModel):
    ram_used_mb: int
    ram_total_mb: int
    cpu_temp_c: float | None
    gpu_temp_c: float | None
    uptime_s: float


class GpuCheckResponse(BaseModel):
    provider: str
    op_latency_ms: float
    status: str
