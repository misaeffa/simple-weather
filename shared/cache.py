import redis.asyncio as redis
from typing import Optional, Literal
from shared.config import config


ForecastType = Literal["today", "tomorrow", "week"]


class Cache:
    """Redis cache manager for weather phrases"""

    def __init__(self):
        self.client: Optional[redis.Redis] = None

    async def connect(self):
        """Create Redis connection"""
        self.client = await redis.from_url(config.REDIS_URL, decode_responses=True)

    async def close(self):
        """Close Redis connection"""
        if self.client:
            await self.client.close()

    async def get_phrase(self, location_id: int, forecast_type: ForecastType = "today") -> Optional[str]:
        """
        Get cached weather phrase for location and forecast type

        Args:
            location_id: Location ID
            forecast_type: Type of forecast (today, tomorrow, week)

        Returns:
            Cached phrase or None
        """
        key = f"weather:location:{location_id}:{forecast_type}"
        return await self.client.get(key)

    async def set_phrase(
        self,
        location_id: int,
        phrase: str,
        forecast_type: ForecastType = "today",
        ttl_seconds: int = 3600
    ):
        """
        Cache weather phrase for location with TTL

        Args:
            location_id: Location ID
            phrase: Weather phrase to cache
            forecast_type: Type of forecast (today, tomorrow, week)
            ttl_seconds: Time to live in seconds (default 1 hour)
        """
        key = f"weather:location:{location_id}:{forecast_type}"
        await self.client.setex(key, ttl_seconds, phrase)

    async def delete_phrase(self, location_id: int, forecast_type: ForecastType = "today"):
        """
        Delete cached phrase for location and forecast type

        Args:
            location_id: Location ID
            forecast_type: Type of forecast (today, tomorrow, week)
        """
        key = f"weather:location:{location_id}:{forecast_type}"
        await self.client.delete(key)

    async def delete_all_phrases(self, location_id: int):
        """
        Delete all cached phrases for a location (all forecast types)

        Args:
            location_id: Location ID
        """
        for forecast_type in ["today", "tomorrow", "week"]:
            await self.delete_phrase(location_id, forecast_type)


# Global cache instance
cache = Cache()
