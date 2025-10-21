"""
Главный файл Telegram-бота "Выборный консультант"
"""
import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import settings
from database import init_db
from bot.utils.auto_init import auto_initialize_all
from bot.utils.elections_updater import start_elections_auto_update
from bot.handlers import (
    start_router,
    faq_router,
    elections_router,
    polling_station_router,
    quiz_router,
    myths_router,
    handbook_router,
    feedback_router,
)

# Настройка логирования
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)

logger = logging.getLogger(__name__)


async def main():
    """Главная функция запуска бота"""
    logger.info("🤖 Запуск бота...")
    
    # Инициализируем базу данных
    await init_db()
    logger.info("✅ База данных инициализирована")
    
    # Автоматическая инициализация всех компонентов
    await auto_initialize_all()
    
    # Запускаем автоматическое обновление данных о выборах в фоне
    asyncio.create_task(start_elections_auto_update())
    logger.info("Автообновление данных о выборах запущено")
    
    # Создаем бота
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    
    # Создаем диспетчер
    dp = Dispatcher()
    
    # Подключаем роутеры
    dp.include_router(start_router)
    dp.include_router(faq_router)
    dp.include_router(elections_router)
    dp.include_router(polling_station_router)
    dp.include_router(quiz_router)
    dp.include_router(myths_router)
    dp.include_router(handbook_router)
    dp.include_router(feedback_router)
    
    logger.info("Роутеры подключены")
    
    # Запускаем polling
    try:
        logger.info("Бот запущен и готов к работе!")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Бот остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)



