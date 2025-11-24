import aiohttp
from typing import Optional, List, Dict, Any
from shared.config import config


# Mapping country codes to flag emojis
COUNTRY_FLAGS = {
    'RU': '🇷🇺', 'US': '🇺🇸', 'GB': '🇬🇧', 'DE': '🇩🇪', 'FR': '🇫🇷',
    'IT': '🇮🇹', 'ES': '🇪🇸', 'UA': '🇺🇦', 'BY': '🇧🇾', 'KZ': '🇰🇿',
    'PL': '🇵🇱', 'TR': '🇹🇷', 'CN': '🇨🇳', 'JP': '🇯🇵', 'IN': '🇮🇳',
}


def get_flag_emoji(country_code: str) -> str:
    """Get flag emoji for country code"""
    return COUNTRY_FLAGS.get(country_code, '🌍')


async def geocode_city(city_name: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Find city coordinates using Open-Meteo Geocoding API

    Args:
        city_name: City name in any language
        max_results: Maximum number of results to return (default 5)

    Returns:
        List of city dictionaries with keys: name, lat, lon, country, country_code, admin1, display_name
        Empty list if no cities found
    """
    params = {
        'name': city_name,
        'count': max_results,
        'language': 'ru',
        'format': 'json'
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(config.GEOCODING_API_URL, params=params) as response:
            if response.status != 200:
                raise Exception(f"Geocoding API error: {response.status}")

            data = await response.json()

            if not data.get('results'):
                return []

            cities = []
            for result in data['results']:
                # Build display name with country and region
                country_code = result.get('country_code', '')
                country = result.get('country', '')
                admin1 = result.get('admin1', '')

                flag = get_flag_emoji(country_code)

                # Format: "Moscow, Russia 🇷🇺" or "Moscow, Idaho, USA 🇺🇸"
                display_parts = [result['name']]
                if admin1 and admin1 != result['name']:
                    display_parts.append(admin1)
                if country:
                    display_parts.append(country)
                display_name = ', '.join(display_parts) + ' ' + flag

                cities.append({
                    'name': result['name'],
                    'lat': result['latitude'],
                    'lon': result['longitude'],
                    'country': country,
                    'country_code': country_code,
                    'admin1': admin1,
                    'display_name': display_name
                })

            return cities
