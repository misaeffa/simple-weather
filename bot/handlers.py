import random
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, WebAppInfo, ReplyKeyboardRemove, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from shared.db import db
from shared.cache import cache
from shared.geocoding import geocode_city
from shared.weather import fetch_weather, generate_and_cache_all_forecasts
from shared.llm import generate_weather_today, generate_weather_tomorrow, generate_weather_week


router = Router()


# Random loading messages
LOADING_MESSAGES = [
    "⏳ Смотрю в окно...",
    "⏳ Советуюсь с облаками...",
    "⏳ Спрашиваю у синоптиков...",
    "⏳ Проверяю термометр...",
    "⏳ Анализирую погоду...",
    "🌡️ Измеряю температуру...",
]


class RegistrationState(StatesGroup):
    waiting_for_city = State()


def get_main_keyboard():
    """Get main reply keyboard with command buttons"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="погода"),
                KeyboardButton(text="настройки")
            ]
        ],
        resize_keyboard=True
    )


def get_weather_keyboard(current_type='today', has_location=True):
    """
    Get inline keyboard for weather with current forecast type marked

    Args:
        current_type: Current forecast type (today, tomorrow, week)
        has_location: Whether user has location set

    Returns:
        InlineKeyboardMarkup with weather buttons
    """
    from shared.config import config

    # First row: Refresh + Active forecast type
    today_text = "сегодня ☑️" if current_type == "today" else "сегодня"
    tomorrow_text = "завтра ☑️" if current_type == "tomorrow" else "завтра"
    week_text = "неделя ☑️" if current_type == "week" else "неделя"

    keyboard = [
        [
            InlineKeyboardButton(text="обновить", callback_data=f"weather:refresh:{current_type}"),
            InlineKeyboardButton(text=today_text, callback_data="weather:today")
        ],
        [
            InlineKeyboardButton(text=tomorrow_text, callback_data="weather:tomorrow"),
            InlineKeyboardButton(text=week_text, callback_data="weather:week")
        ]
    ]

    # Always add WebApp button
    webapp_url = getattr(config, 'WEBAPP_URL', 'https://your-domain.com')
    keyboard.append([
        InlineKeyboardButton(
            text="приложение",
            web_app=WebAppInfo(url=webapp_url)
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_settings_keyboard():
    """Get inline keyboard for settings"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="сменить локацию", callback_data="settings:change_location")]
    ])


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Handle /start command"""
    # Check if user already registered
    location = await db.get_user_location(message.from_user.id)

    if location:
        # Show main keyboard with temporary message
        keyboard_msg = await message.answer("...", reply_markup=get_main_keyboard())
        # User has location - show weather with inline keyboard
        await send_weather(
            message=message,
            location_id=location['id'],
            forecast_type="today",
            is_new_message=True
        )
        # Delete temporary message
        await keyboard_msg.delete()
    else:
        # No location - ask for city
        await message.answer(
            "👋 привет! я погодный бот.\n\n"
            "отправьте название вашего города, чтобы начать."
        )
        await state.set_state(RegistrationState.waiting_for_city)


@router.message(Command("weather"))
async def cmd_weather(message: Message, show_keyboard: bool = True):
    """Handle /weather command - show weather"""
    location = await db.get_user_location(message.from_user.id)

    if not location:
        await message.answer(
            "сначала выберите город.\n"
            "отправьте /start для начала."
        )
        return

    # Show main keyboard only if requested (first time)
    keyboard_msg = None
    if show_keyboard:
        keyboard_msg = await message.answer("...", reply_markup=get_main_keyboard())

    # Show today's weather
    await send_weather(
        message=message,
        location_id=location['id'],
        forecast_type="today",
        is_new_message=True
    )

    # Delete temporary message if it was created
    if keyboard_msg:
        await keyboard_msg.delete()


@router.message(Command("settings"))
async def cmd_settings(message: Message):
    """Handle /settings command - show settings"""
    location = await db.get_user_location(message.from_user.id)

    if not location:
        await message.answer(
            "сначала выберите город.\n"
            "отправьте /start для начала."
        )
        return

    # Show current location with change button
    city_name = location['name'].lower()
    await message.answer(
        f"задана локация: {city_name}",
        reply_markup=get_settings_keyboard()
    )


@router.message(RegistrationState.waiting_for_city)
async def process_city_input(message: Message, state: FSMContext):
    """Process city name from user"""
    city_name = message.text.strip()

    # Geocode city - now returns a list
    cities = await geocode_city(city_name)

    if not cities:
        await message.answer(
            "🤔 не могу найти этот город. может, опечатка?"
        )
        return

    # If only one city found - auto-select it
    if len(cities) == 1:
        city = cities[0]
        await select_city(message, state, city)
        return

    # Multiple cities - show selection buttons
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text=city['display_name'].lower(),
                callback_data=f"city:{city['lat']}:{city['lon']}:{city['name']}"
            )]
            for city in cities
        ]
    )

    await message.answer(
        f"найдено несколько городов с названием '{city_name.lower()}'.\nвыберите нужный:",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("city:"))
async def callback_city_selection(callback: CallbackQuery, state: FSMContext):
    """Handle city selection from inline keyboard"""
    # Answer callback immediately to prevent timeout
    try:
        await callback.answer()
    except Exception:
        pass  # Callback might have already expired

    # Parse callback data: "city:lat:lon:name"
    parts = callback.data.split(":", 3)
    lat = float(parts[1])
    lon = float(parts[2])
    name = parts[3]

    city = {
        'name': name,
        'lat': lat,
        'lon': lon
    }

    # Delete the message with buttons
    await callback.message.delete()

    # Select the city
    await select_city(callback.message, state, city, callback.from_user.id)


async def select_city(message: Message, state: FSMContext, city: dict, user_id: int = None):
    """
    Save selected city and send initial weather

    Args:
        message: Message object
        state: FSM context
        city: City dictionary with name, lat, lon
        user_id: User ID (optional, uses message.from_user.id if not provided)
    """
    name = city['name']
    lat = city['lat']
    lon = city['lon']

    telegram_id = user_id or message.from_user.id

    # Save to database
    location_id = await db.get_or_create_location(name, lat, lon)
    await db.get_or_create_user(telegram_id, location_id)

    await state.clear()

    # Show main keyboard
    await message.answer(
        f"✅ отлично! ваш город: {name.lower()}",
        reply_markup=get_main_keyboard()
    )

    # Generate and cache all 3 forecasts in parallel
    loading_msg = await message.answer(
        random.choice(LOADING_MESSAGES),
        reply_markup=get_weather_keyboard('today', True)
    )

    try:
        phrase_today = await generate_and_cache_all_forecasts(location_id, lat, lon)
        await loading_msg.edit_text(
            phrase_today.lower(),
            reply_markup=get_weather_keyboard('today', True)
        )
    except Exception as e:
        await loading_msg.edit_text(
            "😔 извините, не удалось получить погоду. попробуйте позже.",
            reply_markup=get_weather_keyboard('today', True)
        )
        print(f"Error generating forecasts: {e}")


@router.callback_query(F.data.startswith("weather:"))
async def callback_weather_action(callback: CallbackQuery):
    """Handle weather inline keyboard button presses"""
    try:
        await callback.answer()
    except Exception:
        pass

    # Parse callback data
    parts = callback.data.split(":", 2)
    action = parts[1]

    # Get user location
    location = await db.get_user_location(callback.from_user.id)
    if not location:
        await callback.answer("сначала выберите город", show_alert=True)
        return

    # Determine forecast type
    if action == "refresh":
        # Refresh current forecast (force reload)
        forecast_type = parts[2] if len(parts) > 2 else "today"
        force_reload = True
    else:
        # Switch to different forecast type
        forecast_type = action  # today, tomorrow, week
        force_reload = False

    # Update weather display
    await send_weather(
        message=callback.message,
        location_id=location['id'],
        forecast_type=forecast_type,
        is_new_message=False,
        force_reload=force_reload
    )


@router.callback_query(F.data.startswith("settings:"))
async def callback_settings(callback: CallbackQuery, state: FSMContext):
    """Handle settings inline keyboard button presses"""
    try:
        await callback.answer()
    except Exception:
        pass

    action = callback.data.split(":", 1)[1]

    if action == "change_location":
        # Ask for new city
        await callback.message.answer("отправьте название нового города:")
        await state.set_state(RegistrationState.waiting_for_city)


@router.message(F.text == "погода")
async def button_weather(message: Message):
    """Handle 'погода' button press"""
    # Don't show keyboard again - it's already visible
    await cmd_weather(message, show_keyboard=False)


@router.message(F.text == "настройки")
async def button_settings(message: Message):
    """Handle 'настройки' button press"""
    await cmd_settings(message)


async def send_weather(
    message: Message,
    location_id: int,
    forecast_type: str,
    is_new_message: bool = True,
    force_reload: bool = False
):
    """
    Send or edit weather phrase

    Args:
        message: Message object
        location_id: Location ID
        forecast_type: Type of forecast (today, tomorrow, week)
        is_new_message: Whether to send new message (True) or edit existing (False)
        force_reload: Whether to force reload from DB (True) or use cache (False)
    """
    keyboard = get_weather_keyboard(forecast_type, True)
    phrase = None

    if force_reload:
        # Force reload: clear cache and get fresh data from database (what scheduler generated)
        await cache.delete_phrase(location_id, forecast_type)
        phrase = await db.refresh_phrase_from_db(location_id, forecast_type)

        if phrase:
            # Found in DB - recache it
            await cache.set_phrase(location_id, phrase, forecast_type, ttl_seconds=3600)
            # Send/edit immediately
            if is_new_message:
                await message.answer(phrase.lower(), reply_markup=keyboard)
            else:
                await message.edit_text(phrase.lower(), reply_markup=keyboard)
            return

        # Not in DB - will fallback to API+LLM below
    else:
        # Normal flow: try cache first
        phrase = await cache.get_phrase(location_id, forecast_type)

        if phrase:
            # Cache hit - send/edit immediately
            if is_new_message:
                await message.answer(phrase.lower(), reply_markup=keyboard)
            else:
                await message.edit_text(phrase.lower(), reply_markup=keyboard)
            return

    # Cache miss or DB miss - generate new phrase via API+LLM
    if is_new_message:
        # Send new message with loading text
        loading_msg = await message.answer(
            random.choice(LOADING_MESSAGES),
            reply_markup=keyboard
        )
    else:
        # Edit existing message with loading text
        loading_msg = message
        await loading_msg.edit_text(
            random.choice(LOADING_MESSAGES),
            reply_markup=keyboard
        )

    try:
        # Get location details
        location = await db.pool.fetchrow(
            "SELECT * FROM locations WHERE id = $1", location_id
        )

        # Fetch weather (slow: API request)
        weather_data = await fetch_weather(location['lat'], location['lon'])

        # Generate phrase based on forecast type (very slow: LLM request)
        if forecast_type == "today":
            phrase = await generate_weather_today(weather_data)
        elif forecast_type == "tomorrow":
            phrase = await generate_weather_tomorrow(weather_data)
        elif forecast_type == "week":
            phrase = await generate_weather_week(weather_data)
        else:
            phrase = await generate_weather_today(weather_data)

        # Save to database and cache
        await db.save_weather_phrase(location_id, phrase, weather_data, forecast_type, 1)
        await cache.set_phrase(location_id, phrase, forecast_type, ttl_seconds=3600)

        # Edit message with final result
        await loading_msg.edit_text(phrase.lower(), reply_markup=keyboard)

    except Exception as e:
        # Edit message with error
        await loading_msg.edit_text(
            "😔 извините, не удалось получить погоду. попробуйте позже.",
            reply_markup=keyboard
        )
        # Log error (in production, use proper logging)
        print(f"Error fetching weather: {e}")
