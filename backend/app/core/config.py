
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application
    app_name: str = "AfriVoice AI"
    environment: str = "development"
    api_prefix: str = "/api/v1"

    # Database
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_database: str = "afrivoice"

    # Authentication
    jwt_secret: str = "development-only-change-this"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    # Frontend and CORS
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173"

    # Email / SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    # Text generation
    ai_mode: Literal["demo", "local", "gateway", "gemini", "ollama"] = "demo"

    # AI Gateway
    ai_gateway_api_key: str = ""
    ai_gateway_model: str = ""

    # Google Gemini
    google_generative_ai_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    # Text-to-speech
    tts_provider: str = "demo"
    edge_tts_voice: str = "en-NG-EzinneNeural"

    # Speech recognition
    asr_provider: str = "demo"
    whisper_model: str = "base"
    groq_api_key: str = ""
    groq_asr_model: str = "whisper-large-v3-turbo"

    # Image generation
    image_provider: str = "cloudflare"

    # Cloudflare Workers AI - Primary image provider
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-1-schnell"

    # Usage limits
    monthly_generation_limit: int = 30
    max_upload_mb: int = 15

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
