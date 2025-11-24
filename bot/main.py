import sys
from pathlib import Path

# Add parent directory to path for shared module imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from shared.config import config
from shared.db import db
from shared.cache import cache
from bot.handlers import router


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Main bot entry point"""
    # Validate configuration
    config.validate()

    # Initialize database and cache
    logger.info("Connecting to database...")
    await db.connect()
    logger.info("Connecting to cache...")
    await cache.connect()

    # Initialize bot
    bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Register handlers
    dp.include_router(router)

    # Set bot commands menu
    await bot.set_my_commands([
        BotCommand(command="weather", description="погода"),
        BotCommand(command="settings", description="настройки")
    ])

    logger.info("Bot started")

    try:
        # Start polling
        await dp.start_polling(bot)
    finally:
        # Cleanup
        logger.info("Shutting down...")
        await db.close()
        await cache.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
