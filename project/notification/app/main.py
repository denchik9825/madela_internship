import asyncio
import logging
import os

from aiogram import Dispatcher, Bot

from app.bot.handlers import router
from app.broker.manager import broker_start, broker_stop

log = logging.getLogger(__name__)

async def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")
    bot = Bot(token=token)
    dp = Dispatcher()
    dp.include_router(router)
    try:
        await broker_start(bot)
        log.info("Notification consumer started")
        await dp.start_polling(bot, close_bot_session=False)
    finally:
        await broker_stop()
        await bot.session.close()
        log.info("Notification consumer stopped")

if __name__ == "__main__":
    asyncio.run(main())
