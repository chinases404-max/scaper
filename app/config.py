from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./auto_apply.db"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    siliconflow_api_key: str | None = None
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1/chat/completions"
    siliconflow_model: str = "Qwen/Qwen2.5-72B-Instruct"
    ai_timeout_sec: int = 60

    nopecha_api_key: str | None = None
    azcaptcha_api_key: str | None = None
    captcha_timeout_sec: int = 90

    proxy_pool: str = ""
    log_level: str = "INFO"

      # Anti-bot settings
    antibot_wait_timeout: int = 30  # seconds to wait for anti-bot to clear
    antibot_max_retries: int = 3
    antibot_enabled: bool = True
    
    # GoWork specific
    gowork_antibot_bypass_enabled: bool = True
    gowork_antibot_wait_seconds: int = 10


settings = Settings()

