#!/usr/bin/env python
"""
Скрипт для принудительной переиндексации данных
Используйте когда нужно обновить документы или участки
"""
import asyncio
import sys
import argparse
import logging

from bot.utils.auto_init import force_reindex_vector_store, force_reload_polling_stations
from scrapers.elections_scraper import ElectionsScraper
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


async def main():
    """Главная функция"""
    parser = argparse.ArgumentParser(description='Принудительная переиндексация данных')
    parser.add_argument(
        '--vector-store',
        action='store_true',
        help='Переиндексировать векторную базу знаний'
    )
    parser.add_argument(
        '--polling-stations',
        action='store_true',
        help='Перезагрузить избирательные участки'
    )
    parser.add_argument(
        '--elections',
        action='store_true',
        help='Полная переиндексация данных о выборах'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Переиндексировать все данные'
    )
    
    args = parser.parse_args()
    
    # Если ничего не указано, показываем помощь
    if not (args.vector_store or args.polling_stations or args.elections or args.all):
        parser.print_help()
        sys.exit(0)
    
    logger.info("=" * 80)
    logger.info("🔄 ПРИНУДИТЕЛЬНАЯ ПЕРЕИНДЕКСАЦИЯ ДАННЫХ")
    logger.info("=" * 80)
    
    success = True
    
    # Переиндексация векторной базы
    if args.vector_store or args.all:
        logger.info("\n📚 Переиндексация векторной базы знаний...")
        if not force_reindex_vector_store():
            success = False
    
    # Перезагрузка избирательных участков
    if args.polling_stations or args.all:
        logger.info("\n🗳️  Перезагрузка избирательных участков...")
        if not await force_reload_polling_stations():
            success = False
    
    # Полная переиндексация выборов
    if args.elections or args.all:
        logger.info("\n📅 Полная переиндексация данных о выборах...")
        logger.info("Удаление старых данных...")
        if os.path.exists('data/elections.json'):
            os.remove('data/elections.json')
            logger.info("✓ Старые данные удалены")
        
        logger.info("Запуск парсера...")
        scraper = ElectionsScraper()
        if not scraper.update_elections_data():
            success = False
            logger.error("✗ Ошибка при парсинге выборов")
        else:
            logger.info("✓ Данные о выборах успешно обновлены")
    
    # Итог
    logger.info("\n" + "=" * 80)
    if success:
        logger.info("✅ ПЕРЕИНДЕКСАЦИЯ ЗАВЕРШЕНА УСПЕШНО!")
    else:
        logger.info("⚠️  ПЕРЕИНДЕКСАЦИЯ ЗАВЕРШЕНА С ОШИБКАМИ")
    logger.info("=" * 80)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))



