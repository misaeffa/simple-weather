import asyncio
import logging
from shared.db import db
from shared.cache import cache
from shared.weather import fetch_weather
from shared.llm import generate_weather_today, generate_weather_tomorrow, generate_weather_week
from shared.config import config


logger = logging.getLogger(__name__)


async def generate_phrases_for_active_locations():
    """
    Generate weather phrases for all locations with active users
    Generates all 3 types: today, tomorrow, week

    This function is called by the scheduler every hour
    """
    logger.info("Starting weather phrase generation...")

    # Get locations with users active in last N days
    locations = await db.get_active_locations(config.ACTIVE_USER_DAYS)
    logger.info(f"Found {len(locations)} active locations")

    success_count = 0
    error_count = 0

    for location in locations:
        try:
            logger.info(f"Processing location: {location['name']}")

            # Fetch weather data (includes 7 days)
            weather_data = await fetch_weather(location['lat'], location['lon'])

            # Generate all 3 forecast types
            phrase_today = await generate_weather_today(weather_data)
            phrase_tomorrow = await generate_weather_tomorrow(weather_data)
            phrase_week = await generate_weather_week(weather_data)

            # Save all 3 forecast types to database and cache in parallel
            await asyncio.gather(
                # Save to database
                db.save_weather_phrase(location['id'], phrase_today, weather_data, "today", 1),
                db.save_weather_phrase(location['id'], phrase_tomorrow, weather_data, "tomorrow", 1),
                db.save_weather_phrase(location['id'], phrase_week, weather_data, "week", 1),
                # Update cache
                cache.set_phrase(location['id'], phrase_today, "today", ttl_seconds=3600),
                cache.set_phrase(location['id'], phrase_tomorrow, "tomorrow", ttl_seconds=3600),
                cache.set_phrase(location['id'], phrase_week, "week", ttl_seconds=3600)
            )

            logger.info(f"Generated phrases for {location['name']}")
            logger.info(f"  Today: {phrase_today}")
            logger.info(f"  Tomorrow: {phrase_tomorrow}")
            logger.info(f"  Week: {phrase_week}")
            success_count += 1

        except Exception as e:
            logger.error(f"Error generating phrase for {location['name']}: {e}")
            error_count += 1

    logger.info(
        f"Phrase generation completed. "
        f"Success: {success_count}, Errors: {error_count}"
    )
