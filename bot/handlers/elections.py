"""
Обработчик информации о выборах и референдумах

Показывает актуальную информацию о текущих и предстоящих выборах,
полученную путем парсинга с официального сайта ЦИК РФ.
"""
import logging
import json
import os
from datetime import datetime
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_back_button, get_main_menu

logger = logging.getLogger(__name__)

router = Router()

# Путь к файлу с данными о выборах
ELECTIONS_FILE = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'elections.json')

# Настройки пагинации
ELECTIONS_PER_PAGE = 10


def load_elections_data():
    """Загрузить данные о выборах из JSON файла"""
    if not os.path.exists(ELECTIONS_FILE):
        logger.warning(f"Файл с данными о выборах не найден: {ELECTIONS_FILE}")
        return None
    
    try:
        with open(ELECTIONS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке данных о выборах: {e}")
        return None


def format_election_button_text(election: dict) -> str:
    """
    Форматирование текста для кнопки выборов
    
    Args:
        election: Данные о выборах
        
    Returns:
        Текст кнопки (Дата - Название)
    """
    # Форматируем дату
    date_str = election.get('date', '')
    if date_str:
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
            date_formatted = date_obj.strftime('%d.%m')
        except:
            date_formatted = date_str
    else:
        date_formatted = '??'
    
    # Обрезаем название до 45 символов для кнопки
    title = election.get('title', 'Без названия')
    if len(title) > 45:
        title = title[:42] + '...'
    
    return f"{date_formatted} - {title}"


def format_election_info(election: dict) -> str:
    """
    Форматирование детальной информации о выборах
    
    Args:
        election: Данные о выборах
        
    Returns:
        Отформатированный текст
    """
    text = f"📋 <b>{election.get('title', 'Без названия')}</b>\n\n"
    
    # Дата
    if election.get('date_formatted'):
        text += f"📅 <b>Дата:</b> {election['date_formatted']}\n"
    elif election.get('date'):
        text += f"📅 <b>Дата:</b> {election['date']}\n"
    
    # Тип выборов
    if election.get('type'):
        text += f"🗳 <b>Тип:</b> {election['type']}\n"
    
    # Регион
    if election.get('region'):
        text += f"🌍 <b>Регион:</b> {election['region']}\n"
    
    # Муниципальное образование (если есть)
    if election.get('municipality'):
        text += f"🏛 <b>Муниципалитет:</b> {election['municipality']}\n"
    
    text += "\n"
    
    # Описание
    if election.get('description'):
        text += f"{election['description']}\n\n"
    
    # Ссылка на конкретные выборы
    if election.get('election_url'):
        text += f"🔗 <b>Дополнительная информация по ссылке:</b>\n{election['election_url']}\n"
    
    return text


def create_elections_keyboard(elections: list, page: int = 0) -> InlineKeyboardMarkup:
    """
    Создание клавиатуры с кнопками выборов и пагинацией
    
    Args:
        elections: Список всех выборов
        page: Номер текущей страницы (начиная с 0)
        
    Returns:
        InlineKeyboardMarkup с кнопками
    """
    # Вычисляем диапазон выборов для текущей страницы
    start_idx = page * ELECTIONS_PER_PAGE
    end_idx = start_idx + ELECTIONS_PER_PAGE
    page_elections = elections[start_idx:end_idx]
    
    # Общее количество страниц
    total_pages = (len(elections) + ELECTIONS_PER_PAGE - 1) // ELECTIONS_PER_PAGE
    
    # Создаем кнопки для выборов на текущей странице
    buttons = []
    for election in page_elections:
        election_id = election.get('id', 0)
        button_text = format_election_button_text(election)
        buttons.append([InlineKeyboardButton(
            text=button_text,
            callback_data=f"election:{election_id}"
        )])
    
    # Добавляем кнопки навигации
    nav_buttons = []
    
    # Кнопка "Назад" (если не первая страница)
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(
            text="◀️ Назад",
            callback_data=f"elections_page:{page-1}"
        ))
    
    # Показываем текущую страницу
    if total_pages > 1:
        nav_buttons.append(InlineKeyboardButton(
            text=f"📄 {page + 1}/{total_pages}",
            callback_data="elections_page:current"
        ))
    
    # Кнопка "Вперед" (если не последняя страница)
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton(
            text="Вперед ▶️",
            callback_data=f"elections_page:{page+1}"
        ))
    
    if nav_buttons:
        buttons.append(nav_buttons)
    
    # Кнопка "Назад в меню"
    buttons.append([InlineKeyboardButton(
        text="🏠 Главное меню",
        callback_data="back_to_main"
    )])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(F.text == "📅 Ближайшие выборы")
async def elections_info(message: Message, state: FSMContext):
    """Информация о текущих и предстоящих выборах - показывает список с кнопками"""
    await state.clear()
    
    elections_data = load_elections_data()
    
    # Проверка на загрузку данных (заглушка при первом запуске)
    if elections_data and elections_data.get("elections"):
        first_election = elections_data["elections"][0]
        if first_election.get('id') == 0 and 'загружается' in first_election.get('title', '').lower():
            await message.answer(
                "⏳ <b>Данные о выборах загружаются</b>\n\n"
                "Идет обновление информации о предстоящих выборах. "
                "Это может занять несколько минут при первом запуске.\n\n"
                "Пожалуйста, попробуйте через 1-2 минуты.\n\n"
                "Актуальная информация доступна на сайте ЦИК:\n"
                "http://www.izbirkom.ru",
                parse_mode="HTML"
            )
            return
    
    if not elections_data or not elections_data.get("elections"):
        text = """
🗳 <b>Информация о выборах</b>

⚠️ В настоящий момент информация о текущих выборах отсутствует.

<b>Где получить актуальную информацию:</b>

🌐 Официальный сайт ЦИК России:
   http://www.izbirkom.ru

📞 Горячая линия ЦИК:
   8-800-200-00-20

📱 Портал Госуслуги:
   https://www.gosuslugi.ru

<b>Вы также можете:</b>
• Обратиться в территориальную избирательную комиссию вашего региона
• Посетить сайт избирательной комиссии вашего региона
• Задать вопрос в разделе FAQ нашего бота
"""
        await message.answer(text, parse_mode="HTML", reply_markup=get_back_button())
        return
    
    elections = elections_data.get("elections", [])
    info = elections_data.get("info", {})
    
    if len(elections) == 0:
        text = "🗳 <b>Текущие и предстоящие выборы</b>\n\n"
        text += "⚠️ Информация о выборах временно недоступна.\n\n"
        text += f"• Сайт ЦИК России: {info.get('website', 'http://www.izbirkom.ru')}\n"
        text += f"• Горячая линия: {info.get('hotline', '8-800-200-00-20')}"
        await message.answer(text, parse_mode="HTML", reply_markup=get_back_button())
        return
    
    # Заголовок с информацией
    text = "🗳 <b>Ближайшие выборы и референдумы</b>\n\n"
    text += f"📊 Найдено выборов: <b>{len(elections)}</b>\n\n"
    text += "👇 Выберите выборы для получения подробной информации:"
    
    # Создаем клавиатуру с кнопками (первая страница)
    keyboard = create_elections_keyboard(elections, page=0)
    
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@router.callback_query(F.data.startswith("elections_page:"))
async def elections_page_callback(callback: CallbackQuery):
    """Обработка навигации по страницам выборов"""
    # Извлекаем номер страницы
    page_data = callback.data.split(":")[1]
    
    if page_data == "current":
        # Игнорируем клик на индикатор страницы
        await callback.answer()
        return
    
    try:
        page = int(page_data)
    except ValueError:
        await callback.answer("❌ Ошибка навигации")
        return
    
    # Загружаем данные
    elections_data = load_elections_data()
    
    if not elections_data or not elections_data.get("elections"):
        await callback.answer("❌ Данные недоступны")
        return
    
    elections = elections_data.get("elections", [])
    
    # Заголовок
    text = "🗳 <b>Ближайшие выборы и референдумы</b>\n\n"
    text += f"📊 Найдено выборов: <b>{len(elections)}</b>\n\n"
    text += "👇 Выберите выборы для получения подробной информации:"
    
    # Создаем клавиатуру для новой страницы
    keyboard = create_elections_keyboard(elections, page=page)
    
    # Обновляем сообщение
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при обновлении страницы: {e}")
        await callback.answer("❌ Ошибка обновления")


@router.callback_query(F.data.startswith("election:"))
async def election_detail_callback(callback: CallbackQuery):
    """Показ детальной информации о конкретных выборах"""
    # Извлекаем ID выборов
    try:
        election_id = int(callback.data.split(":")[1])
    except (ValueError, IndexError):
        await callback.answer("❌ Ошибка получения данных")
        return
    
    # Загружаем данные
    elections_data = load_elections_data()
    
    if not elections_data or not elections_data.get("elections"):
        await callback.answer("❌ Данные недоступны")
        return
    
    elections = elections_data.get("elections", [])
    
    # Находим нужные выборы
    election = None
    for e in elections:
        if e.get('id') == election_id:
            election = e
            break
    
    if not election:
        await callback.answer("❌ Выборы не найдены")
        return
    
    # Форматируем детальную информацию
    text = format_election_info(election)
    
    # Добавляем кнопку возврата
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="◀️ Назад к списку",
            callback_data="back_to_elections_list"
        )],
        [InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="back_to_main"
        )]
    ])
    
    # Отправляем новое сообщение с детальной информацией
    try:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при отправке деталей выборов: {e}")
        await callback.answer("❌ Ошибка отображения")


@router.callback_query(F.data == "back_to_elections_list")
async def back_to_list_callback(callback: CallbackQuery):
    """Возврат к списку выборов"""
    # Загружаем данные
    elections_data = load_elections_data()
    
    if not elections_data or not elections_data.get("elections"):
        await callback.answer("❌ Данные недоступны")
        return
    
    elections = elections_data.get("elections", [])
    
    # Заголовок
    text = "🗳 <b>Ближайшие выборы и референдумы</b>\n\n"
    text += f"📊 Найдено выборов: <b>{len(elections)}</b>\n\n"
    text += "👇 Выберите выборы для получения подробной информации:"
    
    # Создаем клавиатуру (первая страница)
    keyboard = create_elections_keyboard(elections, page=0)
    
    # Отправляем новое сообщение
    try:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        await callback.answer()
    except Exception as e:
        logger.error(f"Ошибка при возврате к списку: {e}")
        await callback.answer("❌ Ошибка")


@router.callback_query(F.data == "back_to_main")
async def back_to_main_callback(callback: CallbackQuery):
    """Возврат в главное меню"""
    await callback.message.answer(
        "Выберите раздел:",
        reply_markup=get_main_menu()
    )
    await callback.answer()


@router.message(F.text == "🗳️ Текущие выборы")
async def elections_info_old(message: Message, state: FSMContext):
    """Старый обработчик (для совместимости)"""
    # Перенаправляем на новый обработчик
    message.text = "📅 Ближайшие выборы"
    await elections_info(message, state)
