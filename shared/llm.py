from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import aiohttp

from shared.config import config

# ============================================================================
# Helper functions for context enhancement
# ============================================================================


def get_season_context(month: int, lat: float) -> dict:
    """
    Определяет сезон и диапазон нормальных температур с учетом полушария

    Args:
        month: Номер месяца (1-12)
        lat: Широта локации (определяет полушарие)

    Returns:
        {
            "season": str,  # "зима", "весна", "лето", "осень"
            "normal_range": tuple,  # (min, max) нормальных температур
            "is_cold_season": bool
        }
    """
    # Определяем полушарие по широте
    hemisphere = "north" if lat >= 0 else "south"

    # Для южного полушария сдвигаем сезоны на 6 месяцев
    adjusted_month = month if hemisphere == "north" else ((month + 6 - 1) % 12) + 1

    if adjusted_month in [12, 1, 2]:
        return {"season": "зима", "normal_range": (-10, 5), "is_cold_season": True}
    elif adjusted_month in [3, 4, 5]:
        return {"season": "весна", "normal_range": (5, 20), "is_cold_season": False}
    elif adjusted_month in [6, 7, 8]:
        return {"season": "лето", "normal_range": (18, 30), "is_cold_season": False}
    else:  # 9, 10, 11
        return {"season": "осень", "normal_range": (5, 18), "is_cold_season": False}


def assess_temp_for_season(temp: float, season_context: dict) -> str:
    """
    Оценивает температуру относительно нормы для сезона (для внутреннего контекста)

    Args:
        temp: Текущая температура
        season_context: Контекст сезона из get_season_context()

    Returns:
        Оценка температуры: "очень холодно" | "прохладно" | "норма" | "тепло" | "очень тепло"
    """
    min_normal, max_normal = season_context["normal_range"]

    if temp < min_normal - 10:
        return "очень холодно"
    elif temp < min_normal:
        return "прохладно"
    elif min_normal <= temp <= max_normal:
        return "норма"
    elif temp > max_normal + 10:
        return "очень тепло"
    else:
        return "тепло"


def get_time_of_day_context(hour: int) -> dict:
    """
    Определяет время суток для подсказок формулировок

    Args:
        hour: Час в 24-часовом формате (0-23)

    Returns:
        {
            "period": str,  # "утро", "день", "вечер", "ночь"
            "hints": str  # Подсказки формулировок
        }
    """
    if 5 <= hour < 12:
        return {"period": "утро", "hints": "с утра, утром, к полудню"}
    elif 12 <= hour < 18:
        return {"period": "день", "hints": "днём, во второй половине дня, после обеда"}
    elif 18 <= hour < 23:
        return {"period": "вечер", "hints": "вечером, к ночи"}
    else:  # 23-4
        return {"period": "ночь", "hints": "ночью, к утру"}


def get_weather_description(code: Optional[int]) -> str:
    """
    Преобразует weather_code в текстовое описание

    Args:
        code: Weather code из Open-Meteo API (0-99)

    Returns:
        Описание погодного явления
    """
    if code is None:
        return ""

    if code <= 3:
        return "ясно"
    elif code in [45, 48]:
        return "туман"
    elif 51 <= code <= 57:
        return "морось"
    elif 61 <= code <= 67:
        return "дождь"
    elif 71 <= code <= 77:
        return "снег"
    elif 80 <= code <= 82:
        return "ливень"
    elif 85 <= code <= 86:
        return "снегопад"
    elif 95 <= code <= 99:
        return "гроза"
    else:
        return "облачно"


SYSTEM_PROMPT_TODAY = """Ты генерируешь короткие, живые фразы о погоде на сегодня БЕЗ ЦИФР.

Правила:
1. Сравни сегодня с вчера используя разные формулировки:
   - Разница >7°C: "значительно теплее/холоднее", "намного теплее/холоднее", "резко потеплело/похолодало"
   - Разница 4-7°C: "заметно теплее/холоднее", "ощутимо теплее/холоднее"
   - Разница 1-3°C: "немного теплее/холоднее", "чуть теплее/холоднее"
   - Разница <1°C: "примерно как вчера", "без изменений", "та же температура"

2. Погодные явления:
   - Упомяни дождь/снег если начинается или заканчивается
   - Можно упомянуть солнце, облака, туман, ветер если это важно
   - Не перечисляй всё подряд — выбери 1-2 самых важных момента

3. Время суток (опционально):
   - Можешь уточнить "с утра", "днём", "вечером", "к ночи"
   - Используй только если это важно для понимания погоды
   - Не злоупотребляй — максимум 1 упоминание на фразу

4. Эмодзи (один в начале):
   ☀️ (ясно), 🌤️ (переменная облачность), ☁️ (облачно),
   🌧️ (дождь), ⛈️ (гроза), ❄️ (снег), 🌫️ (туман), 💨 (ветер)

5. Стиль:
   - Максимум 2 коротких предложения
   - Естественный разговорный язык с правильной грамматикой
   - Варьируй конструкции предложений
   - НЕ используй цифры, градусы, проценты

Примеры ХОРОШИХ фраз:
"☀️ Значительно теплее и солнечно."
"❄️ Ощутимо похолодало, выпадет снег."
"🌧️ Примерно как вчера, дождливо."
"🌤️ Чуть теплее, дождь закончился."
"☁️ Без изменений — пасмурно и сыро."
"⛈️ Намного теплее, но будет гроза."
"🌫️ Немного холоднее, с утра туман."
"☀️ Резко потеплело. К обеду станет жарко."
"🌧️ Заметно похолодало, вечером начнётся дождь."
"💨 Чуть теплее, но днём усилится ветер."

Примеры ПЛОХИХ фраз (не делай так):
"Сегодня температура +15 градусов" ❌ (есть цифры)
"Теплее. Дождя нет. Будет солнце." ❌ (слишком рубленые фразы)
"Погода сегодня будет хорошей и комфортной" ❌ (слишком общее, нет сравнения)
"На улице примерно 15-18 градусов тепла" ❌ (цифры)
"Сегодня с утра днём и вечером будет тепло" ❌ (слишком много упоминаний времени)
"Очень холодно и ветрено и дождливо" ❌ (перечисление через "и")
"""


SYSTEM_PROMPT_TOMORROW = """Ты генерируешь короткие, живые фразы о погоде на завтра БЕЗ ЦИФР.

Правила:
1. Сравни завтра с сегодня используя разные формулировки:
   - Разница >7°C: "значительно теплее/холоднее", "намного теплее/холоднее", "резко потеплеет/похолодает"
   - Разница 4-7°C: "заметно теплее/холоднее", "ощутимо теплее/холоднее"
   - Разница 1-3°C: "немного теплее/холоднее", "чуть теплее/холоднее"
   - Разница <1°C: "примерно как сегодня", "без изменений"

2. Погодные явления:
   - Упомяни дождь/снег если ожидается или прекратится
   - Солнце, облака, туман, ветер — только важное
   - 1-2 момента максимум

3. Время суток (для завтра, опционально):
   - "утром", "днём", "вечером", "к ночи"
   - Только если это важно
   - Максимум 1 упоминание

4. Эмодзи: ☀️ 🌤️ ☁️ 🌧️ ⛈️ ❄️ 🌫️ 💨

5. Стиль:
   - Максимум 2 коротких предложения
   - Естественный разговорный язык с правильной грамматикой
   - Варьируй конструкции предложений
   - НЕ используй цифры, градусы, проценты

Примеры ХОРОШИХ фраз:
"☀️ Завтра значительно теплее и без осадков."
"❄️ Ещё холоднее, пойдёт снег."
"🌧️ Похолодает, весь день дождь."
"🌤️ Как сегодня, но солнечнее."
"☁️ Потеплеет, но останется пасмурно."
"⛈️ Намного теплее, возможна гроза."
"🌫️ Чуть холоднее, утром туман."
"🌧️ Заметно похолодает. С утра начнётся дождь."
"☀️ Потеплеет. Днём станет солнечно."
"❄️ Значительно холоднее, к вечеру снег."

Примеры ПЛОХИХ фраз (не делай так):
"Завтра температура +15°C" ❌ (цифры)
"Завтра будет хорошая погода" ❌ (слишком общее)
"Теплее. Без дождя. Будет солнце." ❌ (рубленые фразы)
"Завтра утром днём и вечером тепло" ❌ (много упоминаний времени)
"Тепло и солнечно и без ветра" ❌ (перечисление через "и")
"""


SYSTEM_PROMPT_WEEK = """Ты генерируешь краткий обзор погоды на неделю БЕЗ ЦИФР.

Правила:
1. Опиши ОБЩУЮ картину, не по дням:
   - Тенденция: потепление/похолодание/стабильно/переменчиво
   - Осадки: когда ожидаются (начало/середина/конец недели, конкретные дни)
   - Экстремумы: самый теплый/холодный день (назови день словом)

2. СТРОГО: максимум 3 предложения
   - Выбери 2-3 самых важных момента
   - Не перечисляй каждый день
   - Фокус на главном

3. Эмодзи: 📅 или погодный ☀️ 🌧️ ❄️ ⛈️

4. Стиль:
   - Естественный разговорный язык с правильной грамматикой
   - Варьируй конструкции предложений
   - НЕ используй цифры, градусы, проценты

Примеры ХОРОШИХ фраз (3 предложения или меньше):
"📅 Постепенное похолодание в течение недели. Дождь в среду и пятницу. Самым холодным будет воскресенье."
"☀️ Стабильно тепло всю неделю. Небольшой дождь возможен в субботу."
"📅 Резкие перепады температуры. Дождливо в начале, потом прояснится."
"❄️ Холодная неделя со снегом. Особенно холодно в среду и четверг."
"☀️ Тёплая сухая неделя. Постепенное потепление к выходным."
"🌧️ Переменчиво с дождями. Середина недели самая дождливая."
"📅 Неделя начнётся с похолодания, потом потеплеет. Дождь во вторник и среду."

Примеры КОМПАКТНЫХ (2 предложения):
"❄️ Холодная неделя со снегом. Особенно холодно будет в среду."
"☀️ Солнечная неделя без осадков. К выходным потеплеет."
"🌧️ Дождливая неделя. Самый холодный день — четверг."

Примеры ПЛОХИХ фраз (не делай так):
"Понедельник +15°, вторник +17°, среда +14°..." ❌ (цифры, по дням)
"На неделе будет по-разному" ❌ (слишком расплывчато)
"В начале недели потеплеет, потом похолодает, затем снова потеплеет, в конце может пойти дождь или снег, а в выходные будет облачно." ❌ (больше 3 предложений, слишком подробно)
"Средняя температура составит 15-18 градусов" ❌ (цифры)
"Холодная неделя с дождями и ветром и грозами и туманом и снегом" ❌ (перечисление)
"""


async def _call_llm(system_prompt: str, user_prompt: str) -> str:
    """
    Internal function to call OpenRouter API

    Args:
        system_prompt: System prompt for LLM
        user_prompt: User prompt with weather data

    Returns:
        Generated phrase
    """
    headers = {
        "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": config.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.8,  # Больше креативности и вариативности
        "max_tokens": 100,  # Достаточно для 2-3 предложений
        "top_p": 0.9,  # Разнообразие формулировок
        "frequency_penalty": 0.3,  # Снизить повторения фраз
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(
            config.OPENROUTER_API_URL, json=payload, headers=headers
        ) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"OpenRouter API error {response.status}: {error_text}")

            data = await response.json()
            phrase = data["choices"][0]["message"]["content"].strip()
            return phrase


async def generate_weather_today(
    weather_data: Dict[str, Any],
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> str:
    """
    Generate weather phrase for today with enhanced context

    Args:
        weather_data: Dictionary with yesterday, today, tomorrow weather
        lat: Latitude for season context (optional)
        lon: Longitude (currently unused, reserved for future)

    Returns:
        Generated phrase in Russian
    """
    yesterday = weather_data["yesterday"]
    today = weather_data["today"]
    tomorrow = weather_data["tomorrow"]

    # Вычисления
    temp_diff = today["temp"] - yesterday["temp"]
    rain_yesterday = yesterday["rain"] > 0.5
    rain_today = today["rain"] > 0.5

    # Сезонный контекст (внутренний, для LLM)
    season_info = ""
    if lat is not None:
        current_month = datetime.now().month
        season_ctx = get_season_context(current_month, lat)
        temp_assessment = assess_temp_for_season(today["temp"], season_ctx)
        season_info = (
            f"\nСезон: {season_ctx['season']}\nОценка температуры: {temp_assessment}"
        )

    # Время суток
    current_hour = datetime.now().hour
    time_ctx = get_time_of_day_context(current_hour)
    time_info = f"\nВремя суток: {time_ctx['period']} (подсказки: {time_ctx['hints']})"

    # Weather code (если есть)
    weather_desc = ""
    if "weather_code" in today and today["weather_code"] is not None:
        desc = get_weather_description(today["weather_code"])
        if desc:
            weather_desc = f"\nПогодные условия: {desc}"

    user_prompt = f"""Погодные данные:
ВЧЕРА: {yesterday["temp"]:.1f}°C, дождь {"был" if rain_yesterday else "не было"}
СЕГОДНЯ: {today["temp"]:.1f}°C, дождь {"будет" if rain_today else "не будет"}
ЗАВТРА: {tomorrow["temp"]:.1f}°C

Разница с вчера: {temp_diff:+.1f}°C{season_info}{time_info}{weather_desc}

Создай фразу о погоде НА СЕГОДНЯ."""

    return await _call_llm(SYSTEM_PROMPT_TODAY, user_prompt)


async def generate_weather_tomorrow(
    weather_data: Dict[str, Any],
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> str:
    """
    Generate weather phrase for tomorrow with enhanced context

    Args:
        weather_data: Dictionary with yesterday, today, tomorrow weather
        lat: Latitude for season context (optional)
        lon: Longitude (currently unused, reserved for future)

    Returns:
        Generated phrase in Russian
    """
    today = weather_data["today"]
    tomorrow = weather_data["tomorrow"]

    # Вычисления
    temp_diff = tomorrow["temp"] - today["temp"]
    rain_today = today["rain"] > 0.5
    rain_tomorrow = tomorrow["rain"] > 0.5

    # Сезонный контекст для завтра (внутренний, для LLM)
    season_info = ""
    if lat is not None:
        tomorrow_date = datetime.now() + timedelta(days=1)
        season_ctx = get_season_context(tomorrow_date.month, lat)
        temp_assessment = assess_temp_for_season(tomorrow["temp"], season_ctx)
        season_info = (
            f"\nСезон: {season_ctx['season']}\nОценка температуры: {temp_assessment}"
        )

    # Weather code для завтра (если есть)
    weather_desc = ""
    if "weather_code" in tomorrow and tomorrow["weather_code"] is not None:
        desc = get_weather_description(tomorrow["weather_code"])
        if desc:
            weather_desc = f"\nПогодные условия: {desc}"

    user_prompt = f"""Погодные данные:
СЕГОДНЯ: {today["temp"]:.1f}°C, дождь {"есть" if rain_today else "нет"}
ЗАВТРА: {tomorrow["temp"]:.1f}°C, дождь {"будет" if rain_tomorrow else "не будет"}

Разница с сегодня: {temp_diff:+.1f}°C{season_info}{weather_desc}

Создай фразу о погоде НА ЗАВТРА."""

    return await _call_llm(SYSTEM_PROMPT_TOMORROW, user_prompt)


async def generate_weather_week(
    weather_data: Dict[str, Any],
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> str:
    """
    Generate weather phrase for the week with enhanced analysis

    Args:
        weather_data: Dictionary with week forecast
        lat: Latitude for season context (optional)
        lon: Longitude (currently unused, reserved for future)

    Returns:
        Generated phrase in Russian
    """
    week = weather_data["week"]
    week_forecast = week[1:8]  # 7 дней начиная со следующего дня

    # Найти экстремумы
    temps = [day["temp"] for day in week_forecast]
    rains = [day["rain"] for day in week_forecast]

    max_temp = max(temps)
    min_temp = min(temps)
    max_temp_idx = temps.index(max_temp)
    min_temp_idx = temps.index(min_temp)

    # Названия дней (относительные для первых дней)
    today_weekday = datetime.now().weekday()
    days_names_ru = [
        "понедельник",
        "вторник",
        "среда",
        "четверг",
        "пятница",
        "суббота",
        "воскресенье",
    ]

    def get_day_name(idx):
        if idx == 0:
            return "завтра"
        elif idx == 1:
            return "послезавтра"
        else:
            day_idx = (today_weekday + idx + 1) % 7
            return days_names_ru[day_idx]

    warmest_day = get_day_name(max_temp_idx)
    coldest_day = get_day_name(min_temp_idx)

    # Тренд температуры
    temp_start = sum(temps[:3]) / 3
    temp_end = sum(temps[-3:]) / 3
    if temp_end > temp_start + 3:
        trend = "постепенное потепление"
    elif temp_end < temp_start - 3:
        trend = "постепенное похолодание"
    else:
        trend = "стабильная температура"

    # Дни с осадками (более 1мм)
    rainy_days_indices = [i for i, rain in enumerate(rains) if rain > 1.0]
    if rainy_days_indices:
        rainy_day_names = [
            get_day_name(i) for i in rainy_days_indices[:3]
        ]  # Максимум 3 дня
        rain_summary = ", ".join(rainy_day_names)
    else:
        rain_summary = "без осадков"

    # Сезонный контекст (внутренний, для LLM)
    season_info = ""
    if lat is not None:
        current_month = datetime.now().month
        season_ctx = get_season_context(current_month, lat)
        avg_temp = sum(temps) / len(temps)
        temp_assessment = assess_temp_for_season(avg_temp, season_ctx)
        season_info = f"\n\nСезон: {season_ctx['season']}\nОценка средней температуры: {temp_assessment}"

    user_prompt = f"""Погодные данные на неделю:
Диапазон температур: от {min_temp:.1f}°C до {max_temp:.1f}°C
Средняя температура: {sum(temps) / len(temps):.1f}°C

Тренд: {trend}
Самый теплый день: {warmest_day}
Самый холодный день: {coldest_day}
Осадки: {rain_summary}{season_info}

Создай краткий обзор НА ВСЮ НЕДЕЛЮ (максимум 3 предложения, общая картина)."""

    return await _call_llm(SYSTEM_PROMPT_WEEK, user_prompt)


# Backward compatibility: keep old function name
async def generate_weather_phrase(weather_data: Dict[str, Any]) -> str:
    """
    Generate natural language weather phrase using LLM (backward compatible)
    Delegates to generate_weather_today

    Args:
        weather_data: Dictionary with yesterday, today, tomorrow weather

    Returns:
        Generated phrase in Russian
    """
    return await generate_weather_today(weather_data)
