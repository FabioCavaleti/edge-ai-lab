# Settings from env vars.
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    app_name: str = "jetson-service"
    version: str = "0.1.0"
    gpu_checkout_time: float = 5.0
    thermal_zone_path: str = "/sys/class/thermal"
    model_path: Path


settings = Settings()
