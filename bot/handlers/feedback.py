"""
Обработчик обратной связи
"""
import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_rating_keyboard, get_back_button
from bot.states import FeedbackForm
from database import save_feedback, get_or_create_user

logger = logging.getLogger(__name__)

router = Router()


@router.message(F.text == "💬 Задать вопрос / Обратная связь")
async def feedback_start(message: Message, state: FSMContext):
    """Начало сбора обратной связи"""
    text = """
💬 <b>Задать вопрос / Обратная связь</b>

Мы ценим ваше мнение! Пожалуйста, расскажите:

• Что вам понравилось в боте?
• Что можно улучшить?
• Какие функции вы хотели бы видеть?
• Возникли ли у вас трудности?

Напишите ваше сообщение:
"""
    
    await message.answer(text, parse_mode="HTML", reply_markup=get_back_button())
    await state.set_state(FeedbackForm.waiting_for_message)


@router.message(FeedbackForm.waiting_for_message)
async def feedback_message(message: Message, state: FSMContext):
    """Получение сообщения обратной связи"""
    # Проверяем, не нажата ли кнопка "Назад"
    if message.text == "🔙 Главное меню":
        await state.clear()
        return
    
    feedback_text = message.text
    
    # Сохраняем текст сообщения
    await state.update_data(feedback_text=feedback_text)
    
    text = """
⭐️ <b>Оцените бота</b>

Насколько вы довольны работой бота?
Выберите оценку от 1 до 5 звезд:
"""
    
    await message.answer(
        text,
        reply_markup=get_rating_keyboard(),
        parse_mode="HTML"
    )
    
    await state.set_state(FeedbackForm.waiting_for_rating)


@router.callback_query(F.data.startswith("rating_"), FeedbackForm.waiting_for_rating)
async def feedback_rating(callback: CallbackQuery, state: FSMContext):
    """Получение оценки"""
    await callback.answer()
    
    rating = int(callback.data.split("_")[1])
    data = await state.get_data()
    feedback_text = data.get("feedback_text", "")
    
    # Получаем пользователя
    user = await get_or_create_user(
        telegram_id=callback.from_user.id,
        username=callback.from_user.username,
        first_name=callback.from_user.first_name,
    )
    
    # Сохраняем обратную связь в базу данных
    try:
        await save_feedback(user.id, feedback_text, rating)
        
        text = f"""
✅ <b>Спасибо за обратную связь!</b>

Ваша оценка: {"⭐️" * rating}

Мы учтем ваши пожелания и постараемся стать лучше!

Если у вас есть вопросы, вы всегда можете:
• Задать их в разделе FAQ
• Обратиться в избирательную комиссию
• Написать нам снова

Удачи на выборах! 🗳️
"""
        
        await callback.message.edit_text(text, parse_mode="HTML")
        await callback.message.answer(
            "Выберите раздел:",
            reply_markup=get_back_button()
        )
    
    except Exception as e:
        logger.error(f"Ошибка при сохранении обратной связи: {e}")
        
        text = """
❌ Произошла ошибка при сохранении вашего отзыва.

Пожалуйста, попробуйте позже или обратитесь в техподдержку.
"""
        
        await callback.message.edit_text(text, parse_mode="HTML")
    
    await state.clear()




