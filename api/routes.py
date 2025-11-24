from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
import asyncio

from api.auth import get_telegram_user_id
from shared.db import db
from shared.cache import cache
from shared.geocoding import geocode_city
from shared.weather import fetch_weather, generate_and_cache_all_forecasts
from shared.llm import generate_weather_today, generate_weather_tomorrow, generate_weather_week


router = APIRouter()


class UserResponse(BaseModel):
    telegram_id: int
    location: Optional[Dict[str, Any]] = None


class WeatherResponse(BaseModel):
    phrase: str
    forecast_type: str
    cached: bool


class CityResponse(BaseModel):
    name: str
    lat: float
    lon: float
    display_name: str
    country: str
    country_code: str


class SetLocationRequest(BaseModel):
    name: str
    lat: float
    lon: float


@router.get("/user", response_model=UserResponse)
async def get_user(telegram_id: int = Depends(get_telegram_user_id)):
    """Get user information and location"""
    location = await db.get_user_location(telegram_id)

    return UserResponse(
        telegram_id=telegram_id,
        location=location
    )


@router.get("/weather", response_model=WeatherResponse)
async def get_weather(
    forecast_type: str = Query("today", regex="^(today|tomorrow|week)$"),
    telegram_id: int = Depends(get_telegram_user_id)
):
    """
    Get weather forecast for user's location

    Args:
        forecast_type: Type of forecast (today, tomorrow, week)
        telegram_id: Validated Telegram user ID
    """
    # Get user location
    location = await db.get_user_location(telegram_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not set for user")

    location_id = location['id']

    # Try to get from cache
    phrase = await cache.get_phrase(location_id, forecast_type)
    if phrase:
        return WeatherResponse(
            phrase=phrase,
            forecast_type=forecast_type,
            cached=True
        )

    # Cache miss - generate ALL forecasts in parallel, return requested one
    try:
        # Fetch weather data
        weather_data = await fetch_weather(location['lat'], location['lon'])

        # Generate all 3 forecasts in parallel
        phrase_today, phrase_tomorrow, phrase_week = await asyncio.gather(
            generate_weather_today(weather_data),
            generate_weather_tomorrow(weather_data),
            generate_weather_week(weather_data)
        )

        # Save all to database and cache in parallel
        await asyncio.gather(
            db.save_weather_phrase(location_id, phrase_today, weather_data),
            db.save_weather_phrase(location_id, phrase_tomorrow, weather_data),
            db.save_weather_phrase(location_id, phrase_week, weather_data),
            cache.set_phrase(location_id, phrase_today, "today", ttl_seconds=3600),
            cache.set_phrase(location_id, phrase_tomorrow, "tomorrow", ttl_seconds=3600),
            cache.set_phrase(location_id, phrase_week, "week", ttl_seconds=3600)
        )

        # Return requested forecast type
        phrase_map = {
            "today": phrase_today,
            "tomorrow": phrase_tomorrow,
            "week": phrase_week
        }

        return WeatherResponse(
            phrase=phrase_map[forecast_type],
            forecast_type=forecast_type,
            cached=False
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch weather: {str(e)}")


@router.get("/cities", response_model=List[CityResponse])
async def search_cities(q: str = Query(..., min_length=2)):
    """
    Search for cities by name

    Args:
        q: Search query (city name)
    """
    cities = await geocode_city(q, max_results=5)

    if not cities:
        return []

    return [
        CityResponse(
            name=city['name'],
            lat=city['lat'],
            lon=city['lon'],
            display_name=city['display_name'],
            country=city['country'],
            country_code=city['country_code']
        )
        for city in cities
    ]


@router.get("/weather/current")
async def get_current_weather(telegram_id: int = Depends(get_telegram_user_id)):
    """
    Get current weather (temperature + weather code) for user's location

    Args:
        telegram_id: Validated Telegram user ID

    Returns:
        Current temperature, weather_code, is_day, and timezone
    """
    # Get user location
    location = await db.get_user_location(telegram_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not set for user")

    try:
        # Fetch current weather
        weather_data = await fetch_weather(location['lat'], location['lon'])
        return {
            **weather_data['current'],
            'timezone': weather_data.get('timezone'),
            'timezone_abbreviation': weather_data.get('timezone_abbreviation')
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch current weather: {str(e)}")


@router.get("/weather/current/public")
async def get_current_weather_public(
    lat: float = Query(...),
    lon: float = Query(...)
):
    """
    Get current weather (public endpoint, no auth required)

    Args:
        lat: Latitude
        lon: Longitude

    Returns:
        Current temperature, weather_code, is_day, and timezone
    """
    try:
        # Fetch current weather
        weather_data = await fetch_weather(lat, lon)
        return {
            **weather_data['current'],
            'timezone': weather_data.get('timezone'),
            'timezone_abbreviation': weather_data.get('timezone_abbreviation')
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch current weather: {str(e)}")


@router.post("/location")
async def set_location(
    location: SetLocationRequest,
    telegram_id: int = Depends(get_telegram_user_id)
):
    """
    Set user's location

    Args:
        location: Location data (name, lat, lon)
        telegram_id: Validated Telegram user ID
    """
    try:
        # Fetch weather to get timezone
        weather_data = await fetch_weather(location.lat, location.lon)
        timezone = weather_data.get('timezone')

        # Save to database with timezone
        location_id = await db.get_or_create_location(
            location.name,
            location.lat,
            location.lon,
            timezone
        )
        await db.get_or_create_user(telegram_id, location_id)

        # Generate and cache all forecasts in background (don't wait)
        asyncio.create_task(
            generate_and_cache_all_forecasts(location_id, location.lat, location.lon)
        )

        return {
            "success": True,
            "location": {
                "id": location_id,
                "name": location.name,
                "timezone": timezone
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to set location: {str(e)}")


@router.get("/weather/public", response_model=WeatherResponse)
async def get_weather_public(
    name: str = Query(...),
    lat: float = Query(...),
    lon: float = Query(...),
    forecast_type: str = Query("today", regex="^(today|tomorrow|week)$")
):
    """
    Get weather forecast (public endpoint, no auth required)

    This endpoint returns cached/DB data when available, only generates via LLM as fallback

    Args:
        name: Location name
        lat: Latitude
        lon: Longitude
        forecast_type: Type of forecast (today, tomorrow, week)
    """
    try:
        # Fetch weather to get timezone
        weather_data = await fetch_weather(lat, lon)
        timezone = weather_data.get('timezone')

        # Get or create location by name and coordinates with timezone
        location_id = await db.get_or_create_location(name, lat, lon, timezone)

        # Try to get from cache first
        phrase = await cache.get_phrase(location_id, forecast_type)
        if phrase:
            return WeatherResponse(
                phrase=phrase,
                forecast_type=forecast_type,
                cached=True
            )

        # Try to get from database
        phrase = await db.get_latest_phrase(location_id, forecast_type)
        if phrase:
            # Found in DB - recache it
            await cache.set_phrase(location_id, phrase, forecast_type, ttl_seconds=3600)
            return WeatherResponse(
                phrase=phrase,
                forecast_type=forecast_type,
                cached=True
            )

        # Not in cache or DB - generate new (fallback)
        # Note: weather_data already fetched above for timezone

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

        # Return requested forecast type
        phrase_map = {
            "today": phrase_today,
            "tomorrow": phrase_tomorrow,
            "week": phrase_week
        }

        return WeatherResponse(
            phrase=phrase_map[forecast_type],
            forecast_type=forecast_type,
            cached=False
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch weather: {str(e)}")
