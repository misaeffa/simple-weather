import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration loaded from environment variables"""

    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

    # Database
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://weather_user:weather_pass@localhost:5432/weather")

    # Redis
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # OpenRouter
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "google/gemini-flash-1.5")
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

    # Weather API
    WEATHER_API_URL = os.getenv("WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast")
    GEOCODING_API_URL = os.getenv("GEOCODING_API_URL", "https://geocoding-api.open-meteo.com/v1/search")

    # Application
    TIMEZONE = os.getenv("TIMEZONE", "Europe/Moscow")
    ACTIVE_USER_DAYS = int(os.getenv("ACTIVE_USER_DAYS", "7"))

    # WebApp
    WEBAPP_URL = os.getenv("WEBAPP_URL", "https://your-domain.com")

    @classmethod
    def validate(cls):
        """Validate required configuration"""
        if not cls.TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN is required")
        if not cls.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY is required")


config = Config()
