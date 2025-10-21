"""
Обработчик викторины
"""
import logging
import json
import os
from typing import Dict, Any
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_quiz_answer_keyboard, get_back_button
from bot.states import QuizState
from database import save_quiz_result, get_or_create_user

logger = logging.getLogger(__name__)

router = Router()


def load_quiz_data() -> Dict[str, Any]:
    """Загрузить вопросы викторины из JSON файла"""
    data_path = "data/quiz.json"
    
    if not os.path.exists(data_path):
        return {"questions": []}
    
    try:
        with open(data_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке викторины: {e}")
        return {"questions": []}


@router.message(F.text == "🧠 Викторина")
async def quiz_start(message: Message, state: FSMContext):
    """Начало викторины"""
    quiz_data = load_quiz_data()
    
    if not quiz_data.get("questions"):
        text = """
🎯 <b>Викторина "Знаешь ли ты свои избирательные права?"</b>

К сожалению, вопросы викторины временно недоступны.
Пожалуйста, попробуйте позже.
"""
        await message.answer(text, parse_mode="HTML", reply_markup=get_back_button())
        return
    
    text = """
🎯 <b>Викторина "Знаешь ли ты свои избирательные права?"</b>

Проверьте свои знания избирательного права!

📝 Вам будет предложено несколько вопросов
✅ Выберите правильный ответ
📊 В конце узнаете свой результат

Начнем?
"""
    
    # Инициализируем состояние викторины
    await state.update_data(
        questions=quiz_data["questions"],
        current_question=0,
        score=0,
    )
    
    await message.answer(text, parse_mode="HTML")
    
    # Отправляем первый вопрос
    await send_question(message, state)
    
    await state.set_state(QuizState.answering)


async def send_question(message: Message, state: FSMContext):
    """Отправить вопрос викторины"""
    data = await state.get_data()
    questions = data.get("questions", [])
    current = data.get("current_question", 0)
    
    if current >= len(questions):
        await finish_quiz(message, state)
        return
    
    question = questions[current]
    
    text = f"""
❓ <b>Вопрос {current + 1} из {len(questions)}</b>

{question['question']}
"""
    
    keyboard = get_quiz_answer_keyboard(question['answers'])
    
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


@router.callback_query(F.data.startswith("quiz_answer_"))
async def quiz_answer(callback: CallbackQuery, state: FSMContext):
    """Обработка ответа на вопрос"""
    await callback.answer()
    
    data = await state.get_data()
    questions = data.get("questions", [])
    current = data.get("current_question", 0)
    score = data.get("score", 0)
    
    if current >= len(questions):
        return
    
    question = questions[current]
    answer_index = int(callback.data.split("_")[-1])
    correct_index = question['correct_answer']
    
    # Проверяем правильность ответа
    is_correct = (answer_index == correct_index)
    
    if is_correct:
        score += 1
        result_text = "✅ <b>Правильно!</b>\n\n"
    else:
        result_text = f"❌ <b>Неправильно.</b>\n\n"
        result_text += f"Правильный ответ: <b>{question['answers'][correct_index]}</b>\n\n"
    
    # Добавляем объяснение
    if question.get('explanation'):
        result_text += f"💡 <i>{question['explanation']}</i>\n"
    
    await callback.message.edit_text(result_text, parse_mode="HTML")
    
    # Обновляем состояние
    await state.update_data(
        current_question=current + 1,
        score=score,
    )
    
    # Отправляем следующий вопрос
    await send_question(callback.message, state)


@router.callback_query(F.data == "quiz_exit")
async def quiz_exit(callback: CallbackQuery, state: FSMContext):
    """Выход из викторины"""
    await callback.answer()
    
    text = """
🚪 <b>Викторина прервана</b>

Вы можете начать заново в любое время!
"""
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer("Выберите раздел:", reply_markup=get_back_button())
    
    await state.clear()


async def finish_quiz(message: Message, state: FSMContext):
    """Завершение викторины и показ результатов"""
    data = await state.get_data()
    score = data.get("score", 0)
    total = len(data.get("questions", []))
    
    percentage = (score / total * 100) if total > 0 else 0
    
    # Определяем оценку
    if percentage >= 90:
        grade = "🏆 Отлично!"
        comment = "Вы отлично знаете избирательное право!"
    elif percentage >= 70:
        grade = "🥈 Хорошо!"
        comment = "У вас хорошие знания, но есть куда расти."
    elif percentage >= 50:
        grade = "🥉 Удовлетворительно"
        comment = "Рекомендуем изучить материалы подробнее."
    else:
        grade = "📚 Нужно подучиться"
        comment = "Изучите справочник избирателя для улучшения знаний."
    
    text = f"""
🎯 <b>Викторина завершена!</b>

{grade}

📊 <b>Ваш результат:</b>
Правильных ответов: {score} из {total}
Процент: {percentage:.1f}%

💬 {comment}

Хотите улучшить свои знания?
• Посетите раздел "Справочник избирателя"
• Изучите FAQ
• Задайте свои вопросы

Спасибо за участие! 🎉
"""
    
    await message.answer(text, parse_mode="HTML", reply_markup=get_back_button())
    
    # Сохраняем результат в базу данных
    try:
        user = await get_or_create_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
        )
        
        await save_quiz_result(user.id, score, total)
    except Exception as e:
        logger.error(f"Ошибка при сохранении результата викторины: {e}")
    
    await state.clear()




