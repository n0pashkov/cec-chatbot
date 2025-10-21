"""
Обработчик команд /start и /help
"""
import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_main_menu
from database import get_or_create_user

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    # Сбрасываем состояние
    await state.clear()
    
    # Создаем или получаем пользователя
    await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        last_name=message.from_user.last_name,
    )
    
    welcome_text = """
👋 Здравствуйте! Я - <b>Выборный консультант</b>, ваш виртуальный помощник по вопросам выборов и референдумов.

🎯 <b>Что я могу:</b>

❓ Отвечать на вопросы о выборах и избирательном праве
🗳️ Предоставлять информацию о текущих выборах
📍 Помочь найти ваш избирательный участок
🎯 Проверить ваши знания в викторине
💬 Развенчивать мифы о выборах
📚 Рассказать о правах избирателей

Выберите интересующий раздел в меню ниже или задайте свой вопрос! 👇
"""
    
    await message.answer(
        welcome_text,
        reply_markup=get_main_menu(),
        parse_mode="HTML"
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    """Обработчик команды /help"""
    help_text = """
📖 <b>Справка по использованию бота</b>

<b>Основные разделы:</b>

❓ <b>Часто задаваемые вопросы</b>
   Ответы на популярные вопросы о выборах

🗳️ <b>Текущие выборы</b>
   Информация о предстоящих и текущих выборах

📍 <b>Найти избирательный участок</b>
   Поиск вашего участка по адресу

🎯 <b>Викторина</b>
   Проверьте свои знания избирательного права

💬 <b>Мифы о выборах</b>
   Развенчание распространенных заблуждений

📚 <b>Справочник избирателя</b>
   Права, обязанности и ответственность

💌 <b>Обратная связь</b>
   Оставьте отзыв или задайте вопрос

<b>Команды:</b>
/start - Начать работу с ботом
/help - Показать эту справку

Просто выберите нужный раздел в меню или напишите свой вопрос!
"""
    
    await message.answer(help_text, parse_mode="HTML")


@router.message(F.text == "🔙 Главное меню")
async def back_to_menu(message: Message, state: FSMContext):
    """Возврат в главное меню"""
    await state.clear()
    
    await message.answer(
        "Вы вернулись в главное меню. Выберите интересующий раздел:",
        reply_markup=get_main_menu()
    )




