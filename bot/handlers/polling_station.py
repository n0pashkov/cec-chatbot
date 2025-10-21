"""
Обработчик поиска избирательного участка
"""
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor
from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, or_

from bot.keyboards import get_back_button
from bot.states import PollingStationSearch
from database import AsyncSessionLocal
from database.models import PollingStation
from scrapers.polling_station_scraper import search_polling_station

logger = logging.getLogger(__name__)

# Создаем ThreadPoolExecutor для запуска синхронного скрапера
# Ограничиваем до 3 одновременных запросов, чтобы не перегружать систему
executor = ThreadPoolExecutor(max_workers=3)

# Семафор для ограничения одновременных поисков через Selenium
from asyncio import Semaphore
search_semaphore = Semaphore(3)  # Максимум 3 одновременных поиска

router = Router()


@router.message(F.text == "📍 Найти избирательный участок")
async def polling_station_start(message: Message, state: FSMContext):
    """Начало поиска избирательного участка"""
    text = """
📍 <b>Поиск избирательного участка</b>

<b>Способ 1: Официальный сайт ЦИК РФ</b>
🌐 <a href="http://www.cikrf.ru/digital-services/nayti-svoy-izbiratelnyy-uchastok/">Найти свой избирательный участок</a>

На этом сайте вы можете:
• Ввести свой адрес и найти участок
• Узнать номер УИК
• Получить контактные данные комиссии
• Посмотреть адрес на карте

<b>Способ 2: Горячая линия ЦИК</b>
📞 8-800-200-00-20 (бесплатно по России)

<b>Способ 3: Поиск через бота</b>
Введите ваш адрес, и я попробую найти информацию в базе данных:

<b>Примеры:</b>
• Москва, ул. Тверская, д. 10
• Санкт-Петербург, Невский проспект, 20
• Казань, ул. Баумана, 15

Введите ваш адрес:
"""
    
    await message.answer(text, parse_mode="HTML", reply_markup=get_back_button(), disable_web_page_preview=False)
    await state.set_state(PollingStationSearch.waiting_for_address)


@router.message(PollingStationSearch.waiting_for_address)
async def polling_station_search(message: Message, state: FSMContext):
    """Поиск избирательного участка по адресу"""
    # Проверяем, не нажата ли кнопка "Назад"
    if message.text == "🔙 Главное меню":
        await state.clear()
        return
    
    address = message.text
    
    # Отправляем сообщение о начале поиска
    search_message = await message.answer(
        "🔍 Ищу избирательный участок через официальный сайт ЦИК РФ...\n"
        "⏳ Это может занять 10-15 секунд, пожалуйста, подождите.",
        parse_mode="HTML"
    )
    
    # Пытаемся найти через сайт ЦИК (запускаем в отдельном потоке)
    # Используем семафор для ограничения одновременных запросов
    try:
        # Проверяем, есть ли свободные слоты
        if search_semaphore.locked():
            await search_message.edit_text(
                "⏳ Пожалуйста, подождите...\n"
                "Сейчас идет обработка других запросов. Ваш запрос будет обработан в течение минуты.",
                parse_mode="HTML"
            )
        
        async with search_semaphore:
            loop = asyncio.get_event_loop()
            station_info = await loop.run_in_executor(executor, search_polling_station, address)
        
        if station_info:
            # Успешно найдено через сайт ЦИК
            text = f"""
✅ <b>Избирательный участок найден!</b>

🏛 <b>УИК №{station_info.uik_number}</b>
📍 <b>Регион:</b> {station_info.region}

<b>📮 Помещение для голосования:</b>
🏠 <b>Адрес:</b> {station_info.address}
"""
            if station_info.phone:
                text += f"📞 <b>Телефон:</b> {station_info.phone}\n"
            
            if station_info.commission_address:
                text += f"""
<b>🏢 Избирательная комиссия:</b>
🏠 <b>Адрес:</b> {station_info.commission_address}
"""
                if station_info.commission_phone:
                    text += f"📞 <b>Телефон:</b> {station_info.commission_phone}\n"
            
            text += """
<b>📋 Что взять с собой:</b>
• Паспорт гражданина РФ
• Можно также использовать другие документы, удостоверяющие личность

<b>💡 Полезные советы:</b>
• Приходите в удобное для вас время в день голосования
• Если не можете прийти в свой участок, можно оформить открепительное удостоверение
• Горячая линия ЦИК: 8-800-200-00-20

💬 Введите другой адрес для поиска или нажмите "🔙 Главное меню"
"""
            
            await search_message.edit_text(text, parse_mode="HTML")
            # НЕ очищаем state, чтобы можно было искать дальше
            return
            
    except Exception as e:
        logger.error(f"Ошибка при поиске через ЦИК: {e}")
    
    # Если не нашли через сайт ЦИК, пытаемся найти в локальной базе
    await search_message.edit_text(
        "⏳ Поиск на сайте ЦИК не дал результатов. Ищу в локальной базе данных...",
        parse_mode="HTML"
    )
    
    async with AsyncSessionLocal() as session:
        # Поиск по частичному совпадению адреса или региона
        query = select(PollingStation).where(
            or_(
                PollingStation.address.ilike(f"%{address}%"),
                PollingStation.region.ilike(f"%{address}%"),
            )
        )
        
        result = await session.execute(query)
        stations = result.scalars().all()
    
    if not stations:
        text = f"""
❌ К сожалению, не удалось найти избирательный участок по адресу: <b>{address}</b>

<b>Что вы можете сделать:</b>

1️⃣ <b>Воспользуйтесь официальным сайтом ЦИК РФ</b>
   🌐 <a href="http://www.cikrf.ru/digital-services/nayti-svoy-izbiratelnyy-uchastok/">Найти свой избирательный участок</a>
   
   На сайте вы можете:
   • Ввести точный адрес с подсказками
   • Увидеть участок на карте
   • Получить полную информацию об УИК

2️⃣ <b>Позвоните на горячую линию ЦИК</b>
   📞 8-800-200-00-20 (бесплатно по России)

3️⃣ <b>Попробуйте ввести адрес в другом формате</b>
   Например: "Москва, Тверская улица, 10"

💬 Введите другой адрес для поиска или нажмите "🔙 Главное меню"
"""
        await search_message.edit_text(text, parse_mode="HTML", disable_web_page_preview=False)
        # НЕ очищаем state, чтобы можно было искать дальше
        return
    
    # Отправляем информацию о найденных участках
    if len(stations) == 1:
        station = stations[0]
        text = f"""
✅ <b>Найден избирательный участок</b>

🏛 <b>УИК №{station.uik_number}</b>
📍 <b>Регион:</b> {station.region}
🏠 <b>Адрес:</b> {station.address}
"""
        
        if station.working_hours:
            text += f"⏰ <b>Часы работы:</b> {station.working_hours}\n"
        
        if station.phone:
            text += f"📞 <b>Телефон:</b> {station.phone}\n"
        
        text += """
\n<b>Что взять с собой:</b>
• Паспорт гражданина РФ
• Можно также использовать другие документы, удостоверяющие личность

<b>Полезные советы:</b>
• Приходите в удобное для вас время в день голосования
• Если не можете прийти в свой участок, можно оформить открепительное удостоверение

💬 Введите другой адрес для поиска или нажмите "🔙 Главное меню"
"""
    else:
        text = f"✅ <b>Найдено участков: {len(stations)}</b>\n\n"
        
        for i, station in enumerate(stations[:5], 1):  # Показываем максимум 5 участков
            text += f"{i}. <b>УИК №{station.uik_number}</b>\n"
            text += f"   📍 {station.region}\n"
            text += f"   🏠 {station.address}\n"
            
            if station.working_hours:
                text += f"   ⏰ {station.working_hours}\n"
            
            text += "\n"
        
        if len(stations) > 5:
            text += f"\n... и еще {len(stations) - 5} участков.\n"
        
        text += """
\nУточните адрес для более точного поиска.

💬 Введите другой адрес для поиска или нажмите "🔙 Главное меню"
"""
    
    await search_message.edit_text(text, parse_mode="HTML")
    # НЕ очищаем state, чтобы можно было искать дальше




