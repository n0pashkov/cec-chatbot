"""
Автоматическое обновление данных о выборах
"""
import logging
import asyncio
from datetime import datetime, timedelta
from scrapers import ElectionsScraper
from config import settings

logger = logging.getLogger(__name__)


class ElectionsUpdater:
    """
    Класс для автоматического обновления данных о выборах
    """
    
    def __init__(self, update_interval_hours: int = None, months_ahead: int = None):
        """
        Инициализация обновлятеля
        
        Args:
            update_interval_hours: Интервал обновления в часах (по умолчанию из настроек)
            months_ahead: Количество месяцев вперед для парсинга (по умолчанию из настроек)
        """
        # Используем настройки из конфигурации
        if update_interval_hours is None:
            update_interval_hours = settings.elections_update_interval_hours
        if months_ahead is None:
            months_ahead = settings.elections_months_ahead
        
        self.update_interval = timedelta(hours=update_interval_hours)
        self.scraper = ElectionsScraper(
            months_ahead=months_ahead,
            use_selenium=settings.elections_use_selenium
        )
        self.last_update = None
        self.is_running = False
        
        logger.info(f"ElectionsUpdater инициализирован: период={months_ahead} мес., интервал={update_interval_hours} ч.")
    
    async def start_auto_update(self):
        """
        Запуск автоматического обновления данных
        """
        if self.is_running:
            logger.warning("Автообновление выборов уже запущено")
            return
        
        self.is_running = True
        logger.info("Запуск автоматического обновления данных о выборах")
        
        # Первое обновление при запуске
        await self.update_now()
        
        # Периодическое обновление
        while self.is_running:
            try:
                # Ждем до следующего обновления
                await asyncio.sleep(self.update_interval.total_seconds())
                
                # Обновляем данные
                await self.update_now()
            
            except asyncio.CancelledError:
                logger.info("Автообновление выборов остановлено")
                break
            except Exception as e:
                logger.error(f"Ошибка в цикле автообновления: {e}", exc_info=True)
                # Продолжаем работу даже при ошибке
                await asyncio.sleep(3600)  # Ждем час перед повторной попыткой
    
    async def update_now(self):
        """
        Немедленное обновление данных
        """
        try:
            logger.info("Начало обновления данных о выборах...")
            
            # Выполняем парсинг в отдельном потоке, чтобы не блокировать event loop
            loop = asyncio.get_event_loop()
            success = await loop.run_in_executor(
                None,
                self.scraper.update_elections_data
            )
            
            if success:
                self.last_update = datetime.now()
                logger.info(f"✅ Данные о выборах успешно обновлены в {self.last_update}")
            else:
                logger.error("❌ Не удалось обновить данные о выборах")
        
        except Exception as e:
            logger.error(f"Ошибка при обновлении данных о выборах: {e}", exc_info=True)
    
    def stop(self):
        """
        Остановка автоматического обновления
        """
        self.is_running = False
        logger.info("Остановка автоматического обновления данных о выборах")


# Глобальный экземпляр обновлятеля
_updater = None


def get_elections_updater() -> ElectionsUpdater:
    """
    Получить глобальный экземпляр обновлятеля
    
    Returns:
        Экземпляр ElectionsUpdater
    """
    global _updater
    if _updater is None:
        _updater = ElectionsUpdater()  # Использует настройки из config.py
    return _updater


async def start_elections_auto_update():
    """
    Запустить автоматическое обновление данных о выборах
    """
    updater = get_elections_updater()
    await updater.start_auto_update()


