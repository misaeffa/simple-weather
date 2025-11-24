import asyncpg
import json
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from shared.config import config


class Database:
    """Database connection manager with helper methods"""

    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        """Create database connection pool"""
        self.pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=2, max_size=10)

    async def close(self):
        """Close database connection pool"""
        if self.pool:
            await self.pool.close()

    async def get_or_create_location(self, name: str, lat: float, lon: float, timezone: Optional[str] = None) -> int:
        """Get existing location or create new one"""
        async with self.pool.acquire() as conn:
            # Try to get existing location
            row = await conn.fetchrow(
                "SELECT id FROM locations WHERE name = $1",
                name
            )
            if row:
                # Update timezone if provided and different
                if timezone:
                    await conn.execute(
                        "UPDATE locations SET timezone = $1 WHERE id = $2",
                        timezone, row['id']
                    )
                return row['id']

            # Create new location
            row = await conn.fetchrow(
                "INSERT INTO locations (name, lat, lon, timezone) VALUES ($1, $2, $3, $4) RETURNING id",
                name, lat, lon, timezone
            )
            return row['id']

    async def get_or_create_user(self, telegram_id: int, location_id: int) -> Dict[str, Any]:
        """Get existing user or create new one"""
        async with self.pool.acquire() as conn:
            # Try to get existing user
            row = await conn.fetchrow(
                "SELECT * FROM users WHERE telegram_id = $1",
                telegram_id
            )
            if row:
                # Update location and last_seen
                await conn.execute(
                    "UPDATE users SET location_id = $1, last_seen = NOW() WHERE telegram_id = $2",
                    location_id, telegram_id
                )
                return dict(row)

            # Create new user
            row = await conn.fetchrow(
                "INSERT INTO users (telegram_id, location_id) VALUES ($1, $2) RETURNING *",
                telegram_id, location_id
            )
            return dict(row)

    async def get_user_location(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Get user's location details"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT l.* FROM locations l
                JOIN users u ON u.location_id = l.id
                WHERE u.telegram_id = $1
                """,
                telegram_id
            )
            return dict(row) if row else None

    async def save_weather_phrase(
        self,
        location_id: int,
        phrase: str,
        weather_data: Dict[str, Any],
        forecast_type: str = "today",
        expires_in_hours: int = 1
    ):
        """Save generated weather phrase to database"""
        expires_at = datetime.now() + timedelta(hours=expires_in_hours)
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO weather_phrases (location_id, phrase, weather_data, forecast_type, expires_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                location_id, phrase, json.dumps(weather_data), forecast_type, expires_at
            )

    async def get_latest_phrase(self, location_id: int, forecast_type: str = "today") -> Optional[str]:
        """Get latest weather phrase for location and forecast type"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT phrase FROM weather_phrases
                WHERE location_id = $1 AND forecast_type = $2 AND expires_at > NOW()
                ORDER BY generated_at DESC
                LIMIT 1
                """,
                location_id, forecast_type
            )
            return row['phrase'] if row else None

    async def refresh_phrase_from_db(self, location_id: int, forecast_type: str) -> Optional[str]:
        """
        Get latest phrase from DB (what scheduler generated) - for refresh action
        Same as get_latest_phrase but more explicit name for refresh use case
        """
        return await self.get_latest_phrase(location_id, forecast_type)

    async def get_active_locations(self, days: int = 7) -> List[Dict[str, Any]]:
        """Get locations with users active in last N days"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT DISTINCT l.* FROM locations l
                JOIN users u ON u.location_id = l.id
                WHERE u.last_seen > NOW() - INTERVAL '{} days'
                """.format(days)
            )
            return [dict(row) for row in rows]


# Global database instance
db = Database()
