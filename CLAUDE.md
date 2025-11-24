# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A minimalist Telegram weather bot that provides weather information through relative comparisons (e.g., "warmer/colder than yesterday") without numbers or technical details. The bot generates natural language weather descriptions using LLM.

**Key Principle**: One text per city - all users in the same city see identical phrases, updated hourly via centralized scheduler.

## Architecture

```
[Telegram Bot] → reads → [Redis Cache] ← writes ← [Hourly Scheduler]
                                                          ↓
                                                   [Weather API]
                                                          ↓
                                                     [LLM API]
```

### Components

- **bot/**: Telegram bot handlers and entry point
- **scheduler/**: Hourly scheduler and LLM phrase generation
- **shared/**: Common utilities (database, cache, weather API)
- **api/**: FastAPI REST server for WebApp
- **webapp/**: Vue.js 3 WebApp frontend (Naive UI)

### Data Flow

1. User requests weather → Bot reads cached phrase from Redis
2. Hourly scheduler fetches weather for active locations → Generates phrase via LLM → Saves to PostgreSQL and Redis
3. Only locations with users active in last 7 days are updated

## Database Schema

**locations**: Cities with lat/lon and user count
**users**: Telegram users linked to locations
**weather_phrases**: Generated phrases cached per location with expiration

## Tech Stack

### Backend
- **Language**: Python 3.10+
- **Database**: PostgreSQL (asyncpg)
- **Cache**: Redis (redis-py)
- **Weather API**: Open-Meteo (free, no API key)
- **Geocoding**: Open-Meteo Geocoding API
- **LLM**: OpenRouter API (supports multiple models)
- **Telegram Bot**: aiogram 3.x
- **Scheduler**: APScheduler
- **API Server**: FastAPI + uvicorn

### Frontend (WebApp)
- **Framework**: Vue 3 (Composition API)
- **UI Library**: Naive UI
- **Build Tool**: Vite
- **HTTP Client**: Axios
- **Telegram Integration**: Telegram WebApp SDK

## LLM Prompt Guidelines

Generate weather phrases WITHOUT numbers, following these rules:
1. Compare today vs yesterday: warmer/colder/about the same
2. Add "заметно/ощутимо" (notably/noticeably) if temperature difference >5°C
3. Mention rain only if it starts or stops
4. Add one emoji at the beginning
5. Maximum 2 sentences

Example output: "☀️ Сегодня заметно теплее, чем вчера. Без осадков."

## Module Structure

The project uses a shared module pattern where:
- `shared/` contains common utilities imported by both bot and scheduler
- Both `bot/main.py` and `scheduler/main.py` add the parent directory to `sys.path` to enable shared imports
- All shared modules (config, db, cache, weather, llm, geocoding) are imported from `shared.*`

## Environment Variables

```env
TELEGRAM_BOT_TOKEN=xxx
DATABASE_URL=postgresql://weather_user:weather_pass@localhost:5432/weather
REDIS_URL=redis://localhost:6379/0
OPENROUTER_API_KEY=xxx
OPENROUTER_MODEL=google/gemini-flash-1.5
WEATHER_API_URL=https://api.open-meteo.com/v1/forecast
GEOCODING_API_URL=https://geocoding-api.open-meteo.com/v1/search
ACTIVE_USER_DAYS=7
WEBAPP_URL=https://your-domain.com
```

## Development Commands

### All-in-one (Docker)
```bash
# Start all services (infrastructure + API + webapp)
docker-compose up -d

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

### Manual (without Docker)

Start infrastructure:
```bash
docker-compose up -d postgres redis
```

Install Python dependencies:
```bash
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

Run bot:
```bash
python bot/main.py
```

Run scheduler:
```bash
python scheduler/main.py
```

Run API server:
```bash
cd api && uvicorn main:app --reload
```

Run WebApp (dev mode):
```bash
cd webapp
npm install
npm run dev
```

## WebApp Development

### Design Philosophy
**Minimalist monochrome design:**
- No unnecessary UI elements
- Only location (editable) and weather text
- Obsidian black (#0f0f0f) for dark theme
- Pearl white (#fafafa) for light theme
- Simple spinner preloader (white on dark, black on light)

### Structure
- **index.html** - HTML entry point with Telegram WebApp SDK (in project root)
- **src/main.js** - Vue app initialization (minimal, no UI library)
- **src/App.vue** - Main component with inline-editable location
- **src/composables/useTelegram.js** - Telegram WebApp integration
- **src/composables/useWeather.js** - API client for weather data
- **src/api/client.js** - Axios HTTP client

### UI Components
- **Location header** - Underlined text, click to edit inline
- **City search** - Borderless input with dropdown autocomplete
- **Time selector** - today/tomorrow/week with underline on active
- **Weather text** - Minimalist display with loading animation
- **Swipe gestures** - Horizontal swipes to switch forecasts (50px minimum)
- **No cards, no tabs** - Pure minimalist layout

### Interactions
- Click time selector to switch forecasts
- Swipe left → next forecast (today → tomorrow → week)
- Swipe right → previous forecast (week → tomorrow → today)
- Haptic feedback on swipe (Telegram WebApp SDK)

### API Endpoints
- `GET /api/user` - Get user and location info
- `GET /api/weather?forecast_type=today|tomorrow|week` - Get weather phrase
- `GET /api/cities?q=query` - Search cities
- `POST /api/location` - Set user location

### Security
- All API requests require `X-Telegram-Init-Data` header
- InitData is validated using HMAC-SHA256 with bot token
- Telegram user ID is extracted from validated data

### Opening WebApp
Users can access WebApp via `/webapp` command in bot, which shows a button with WebApp URL.

## MVP Scope Limitations

**NOT included in MVP**:
- Phrase personalization
- Push notifications
- Weather history
- Custom update times
- Multi-language support

**Simplifications**:
- Single timezone (Moscow time)
- Russian language only
- Minimal edge case handling

## Target Metrics

- Response time < 500ms
- LLM cost < $5/day
- Uptime > 99%
