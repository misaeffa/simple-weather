# Weather Bot

Минималистичный Telegram-бот для показа погоды через относительные сравнения ("теплее/холоднее чем вчера") без цифр и технических деталей.

## Особенности

- 🌤️ Естественное описание погоды через LLM
- 🔄 Централизованная генерация - один текст на город
- ⚡ Быстрые ответы через Redis кеш
- 📊 Обновление каждый час автоматически

## Технологический стек

- **Python 3.10+**
- **aiogram** - Telegram Bot API
- **PostgreSQL** - основное хранилище
- **Redis** - кеширование фраз
- **OpenRouter** - доступ к LLM API
- **Open-Meteo** - бесплатное API погоды

## Быстрый старт

### 1. Установка зависимостей

```bash
# Создать виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows

# Установить зависимости
pip install -r requirements.txt
```

### 2. Настройка окружения

```bash
# Скопировать шаблон
cp .env.example .env

# Отредактировать .env и добавить:
# - TELEGRAM_BOT_TOKEN (получить у @BotFather)
# - OPENROUTER_API_KEY (зарегистрироваться на openrouter.ai)
```

### 3. Запуск инфраструктуры

```bash
# Поднять PostgreSQL и Redis
docker-compose up -d

# База данных инициализируется автоматически из migrations/001_initial_schema.sql
```

### 4. Запуск бота

```bash
# В первом терминале - запустить бота
python bot/main.py
```

### 5. Запуск планировщика

```bash
# Во втором терминале - запустить планировщик
python scheduler/main.py
```

## Структура проекта

```
weather-bot/
├── bot/                    # Telegram бот
│   ├── handlers.py         # Обработчики команд
│   └── main.py             # Точка входа бота
├── scheduler/              # Планировщик обновлений
│   ├── generator.py        # Генерация фраз
│   └── main.py             # Точка входа планировщика
├── shared/                 # Общие утилиты
│   ├── config.py           # Конфигурация
│   ├── db.py               # Работа с PostgreSQL
│   ├── cache.py            # Работа с Redis
│   ├── weather.py          # Open-Meteo API
│   ├── llm.py              # OpenRouter API
│   └── geocoding.py        # Геокодинг городов
├── migrations/             # SQL миграции
│   └── 001_initial_schema.sql
├── docker-compose.yml      # PostgreSQL + Redis
├── requirements.txt        # Python зависимости
└── .env.example            # Шаблон переменных окружения
```

## Как это работает

1. **Регистрация пользователя**:
   - Пользователь отправляет `/start`
   - Указывает название города
   - Бот сохраняет пользователя и локацию в БД

2. **Получение погоды**:
   - Пользователь отправляет любое сообщение
   - Бот читает фразу из Redis кеша
   - Если кеша нет - генерирует новую фразу

3. **Планировщик (каждый час)**:
   - Получает список активных локаций (пользователи заходили за последние 7 дней)
   - Запрашивает погоду из Open-Meteo API
   - Генерирует фразу через LLM
   - Сохраняет в PostgreSQL и Redis

## Примеры фраз

- "☀️ Сегодня заметно теплее, чем вчера. Без осадков."
- "❄️ Ощутимо похолодало. Завтра ещё холоднее."
- "🌧️ Примерно как вчера, но начнётся дождь."

## Команды разработки

```bash
# Остановить инфраструктуру
docker-compose down

# Посмотреть логи PostgreSQL
docker-compose logs postgres

# Посмотреть логи Redis
docker-compose logs redis

# Подключиться к PostgreSQL
docker exec -it weather-bot-postgres psql -U weather_user -d weather

# Подключиться к Redis CLI
docker exec -it weather-bot-redis redis-cli
```

## Переменные окружения

| Переменная | Описание | Обязательная |
|------------|----------|--------------|
| `TELEGRAM_BOT_TOKEN` | Токен от @BotFather | ✅ |
| `OPENROUTER_API_KEY` | API ключ OpenRouter | ✅ |
| `OPENROUTER_MODEL` | Модель LLM (по умолчанию: google/gemini-flash-1.5) | ❌ |
| `DATABASE_URL` | URL подключения к PostgreSQL | ❌ |
| `REDIS_URL` | URL подключения к Redis | ❌ |
| `ACTIVE_USER_DAYS` | Дней для определения активных пользователей (по умолчанию: 7) | ❌ |

## Лицензия

MIT
