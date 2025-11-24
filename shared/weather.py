import aiohttp
import asyncio
from typing import Dict, Any, List
from datetime import datetime, timedelta
from shared.config import config


async def fetch_weather(lat: float, lon: float) -> Dict[str, Any]:
    """
    Fetch weather data from Open-Meteo API for yesterday, today, and next 7 days

    Returns:
        {
            'current': {'temp': float, 'weather_code': int, 'is_day': int},
            'yesterday': {'temp': float, 'rain': float},
            'today': {'temp': float, 'rain': float},
            'tomorrow': {'temp': float, 'rain': float},
            'week': [
                {'date': 'YYYY-MM-DD', 'temp': float, 'rain': float},
                ...
            ]
        }
    """
    # Calculate dates
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)
    week_end = today + timedelta(days=7)  # Next 7 days

    params = {
        'latitude': lat,
        'longitude': lon,
        'current': 'temperature_2m,weather_code,is_day',
        'daily': 'temperature_2m_max,precipitation_sum',
        'timezone': 'auto',
        'start_date': yesterday.isoformat(),
        'end_date': week_end.isoformat()
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(config.WEATHER_API_URL, params=params) as response:
            if response.status != 200:
                raise Exception(f"Weather API error: {response.status}")

            data = await response.json()
            daily = data['daily']
            current = data['current']

            # Build week forecast (days 0-7: yesterday to +7 days)
            week_forecast = []
            for i in range(len(daily['time'])):
                week_forecast.append({
                    'date': daily['time'][i],
                    'temp': daily['temperature_2m_max'][i],
                    'rain': daily['precipitation_sum'][i]
                })

            return {
                'timezone': data.get('timezone'),
                'timezone_abbreviation': data.get('timezone_abbreviation'),
                'current': {
                    'temp': current['temperature_2m'],
                    'weather_code': current['weather_code'],
                    'is_day': current['is_day']
                },
                'yesterday': {
                    'temp': daily['temperature_2m_max'][0],
                    'rain': daily['precipitation_sum'][0]
                },
                'today': {
                    'temp': daily['temperature_2m_max'][1],
                    'rain': daily['precipitation_sum'][1]
                },
                'tomorrow': {
                    'temp': daily['temperature_2m_max'][2],
                    'rain': daily['precipitation_sum'][2]
                },
                'week': week_forecast  # All days including yesterday, today, tomorrow + next 7
            }


async def generate_and_cache_all_forecasts(location_id: int, lat: float, lon: float) -> str:
    """
    Generate all 3 weather forecasts (today/tomorrow/week) in parallel and cache them

    Args:
        location_id: Database location ID
        lat: Latitude
        lon: Longitude

    Returns:
        str: Today's weather phrase
    """
    from shared.llm import generate_weather_today, generate_weather_tomorrow, generate_weather_week
    from shared.db import db
    from shared.cache import cache

    # Fetch weather data once
    weather_data = await fetch_weather(lat, lon)

    # Generate all 3 forecasts in parallel
    phrase_today, phrase_tomorrow, phrase_week = await asyncio.gather(
        generate_weather_today(weather_data),
        generate_weather_tomorrow(weather_data),
        generate_weather_week(weather_data)
    )

    # Save all to database and cache in parallel
    await asyncio.gather(
        db.save_weather_phrase(location_id, phrase_today, weather_data, "today", 1),
        db.save_weather_phrase(location_id, phrase_tomorrow, weather_data, "tomorrow", 1),
        db.save_weather_phrase(location_id, phrase_week, weather_data, "week", 1),
        cache.set_phrase(location_id, phrase_today, "today", ttl_seconds=3600),
        cache.set_phrase(location_id, phrase_tomorrow, "tomorrow", ttl_seconds=3600),
        cache.set_phrase(location_id, phrase_week, "week", ttl_seconds=3600)
    )

    return phrase_today
