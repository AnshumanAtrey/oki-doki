from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="OMI_", extra="ignore")

    user_id: str = "dev-user-1"
    animal: str = "panda"
    serial_port: str = ""
    llm_budget_per_hour: int = 10
    log_level: str = "INFO"
    model_big: str = "gemini-2.5-pro"
    model_cheap: str = "gemini-2.5-flash"

    # Non-prefixed (provider keys)
    google_api_key: str = Field("", alias="GOOGLE_API_KEY")
    supabase_url: str = Field("", alias="SUPABASE_URL")
    supabase_anon_key: str = Field("", alias="SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field("", alias="SUPABASE_SERVICE_ROLE_KEY")
    elevenlabs_api_key: str = Field("", alias="ELEVENLABS_API_KEY")

    data_dir: Path = Path.home() / "Library" / "Application Support" / "OmiCompanion"
    db_path: Path = Field(default_factory=lambda: Path.home() / "Library" / "Application Support" / "OmiCompanion" / "local.db")


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)

# Defensive scrub: if someone's .env has an inline comment ("/dev/tty... # blah"),
# treat the junk as empty. Keeps MockHardware fallback working.
def _scrub(v: str) -> str:
    v = (v or "").split("#", 1)[0].strip()
    return v if v.startswith(("/dev/", "COM", "/tmp/")) else ""

settings.serial_port = _scrub(settings.serial_port)
