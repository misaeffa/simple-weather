import sys
from pathlib import Path

# Add parent directory to path for shared module imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from shared.config import config
from shared.db import db
from shared.cache import cache
from scheduler.generator import generate_phrases_for_active_locations


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def scheduled_job():
    """Wrapper for the generation job with error handling"""
    try:
        logger.info(f"Starting scheduled job at {datetime.now()}")
        await generate_phrases_for_active_locations()
        logger.info(f"Scheduled job completed at {datetime.now()}")
    except Exception as e:
        logger.error(f"Error in scheduled job: {e}", exc_info=True)


async def main():
    """Main scheduler entry point"""
    # Validate configuration
    config.validate()

    # Initialize database and cache
    logger.info("Connecting to database...")
    await db.connect()
    logger.info("Connecting to cache...")
    await cache.connect()

    # Create scheduler
    scheduler = AsyncIOScheduler()

    # Schedule job to run every hour at minute 0
    scheduler.add_job(
        scheduled_job,
        trigger=CronTrigger(minute=0),  # Run at XX:00 every hour
        id='generate_weather_phrases',
        name='Generate weather phrases for active locations',
        replace_existing=True
    )

    # Also run immediately on startup
    logger.info("Running initial phrase generation...")
    await scheduled_job()

    # Start scheduler
    scheduler.start()
    logger.info("Scheduler started. Next run at next hour.")

    try:
        # Keep the scheduler running
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down scheduler...")
        scheduler.shutdown()
        await db.close()
        await cache.close()


if __name__ == "__main__":
    asyncio.run(main())
