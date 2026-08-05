# Settings from env vars.
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# docker-gpu/app/core/config.py -> docker-gpu/app/. Computed from this file's own
# location so it's correct no matter which directory a command happens to be run
# from (pytest at the repo root, uv run from app/, or inside the container).
APP_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=APP_DIR / ".env")
    app_name: str = "jetson-service"
    version: str = "0.1.0"
    thermal_zone_path: str = "/sys/class/thermal"
    # Real default so the app doesn't hard-crash with no env/`.env` at all; the
    # container's real MODEL_PATH env var still overrides this, same as `.env` does
    # locally — pydantic-settings always prefers the real environment over a default.
    model_path: Path = APP_DIR / "models" / "tiny_matmul.onnx"


settings = Settings()
