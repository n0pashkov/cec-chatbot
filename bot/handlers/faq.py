"""
Обработчик часто задаваемых вопросов (FAQ)
Реализует двухрежимный подход:
1. Готовые вопросы и ответы из faq.json
2. Свободные вопросы с обработкой через AI
"""
import logging
import json
import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import (
    get_faq_mode_keyboard, 
    get_faq_questions_keyboard,
    get_faq_answer_keyboard,
    get_back_button,
    get_main_menu
)
from bot.states import FAQState
from rag import VectorStore, LLMClient
from database import save_message, get_or_create_user

logger = logging.getLogger(__name__)

router = Router()

# Инициализируем RAG систему (будет создан один раз)
vector_store = None
llm_client = None

# Путь к файлу с FAQ
FAQ_FILE = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'faq.json')


def load_faq_data():
    """Загрузить данные FAQ из JSON файла"""
    try:
        with open(FAQ_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('questions', [])
    except Exception as e:
        logger.error(f"Ошибка при загрузке FAQ: {e}")
        return []


def get_question_by_id(question_id: int):
    """Получить вопрос по ID"""
    questions = load_faq_data()
    for q in questions:
        if q['id'] == question_id:
            return q
    return None


def get_rag_system():
    """Получить RAG систему (ленивая инициализация)"""
    global vector_store, llm_client
    
    if vector_store is None:
        vector_store = VectorStore()
    
    if llm_client is None:
        llm_client = LLMClient()
    
    return vector_store, llm_client


# ========== ГЛАВНОЕ МЕНЮ FAQ ==========

@router.message(F.text == "🗳 О выборах и референдумах")
async def faq_main_menu(message: Message, state: FSMContext):
    """Главное меню FAQ - выбор режима"""
    await state.clear()
    
    text = """
🗳 <b>О выборах и референдумах</b>

Выберите удобный для вас способ получения информации:

📋 <b>Часто задаваемые вопросы</b>
   Готовые ответы на популярные вопросы

🤖 <b>Спросить у чат-бота</b>
   Задайте любой вопрос, и я найду ответ в базе знаний
"""
    
    await message.answer(
        text,
        reply_markup=get_faq_mode_keyboard(),
        parse_mode="HTML"
    )


# ========== РЕЖИМ 1: ГОТОВЫЕ ВОПРОСЫ ==========

@router.callback_query(F.data == "faq_list")
async def show_faq_list(callback: CallbackQuery, state: FSMContext):
    """Показать список готовых вопросов из faq.json"""
    await callback.answer()
    
    questions = load_faq_data()
    
    if not questions:
        await callback.message.edit_text(
            "⚠️ Не удалось загрузить список вопросов. Попробуйте позже.",
            reply_markup=get_faq_mode_keyboard()
        )
        return
    
    text = """
📋 <b>Часто задаваемые вопросы</b>

Выберите интересующий вас вопрос из списка ниже:
"""
    
    await callback.message.edit_text(
        text,
        reply_markup=get_faq_questions_keyboard(questions),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("faq_q_"))
async def show_faq_answer(callback: CallbackQuery, state: FSMContext):
    """Показать ответ на выбранный вопрос"""
    await callback.answer()
    
    # Извлекаем ID вопроса из callback_data
    question_id = int(callback.data.split("_")[-1])
    
    question_data = get_question_by_id(question_id)
    
    if not question_data:
        await callback.answer("❌ Вопрос не найден", show_alert=True)
        return
    
    # Сохраняем текущий вопрос в состоянии для возможности уточнения
    await state.update_data(
        current_question=question_data['question'],
        current_answer=question_data['answer'],
        question_id=question_id
    )
    await state.set_state(FAQState.viewing_answer)
    
    text = f"""
<b>❓ {question_data['question']}</b>

{question_data['answer']}

━━━━━━━━━━━━━━━━━━━━

Вы можете уточнить этот ответ через чат-бота или вернуться к списку вопросов.
"""
    
    await callback.message.edit_text(
        text,
        reply_markup=get_faq_answer_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "faq_back_to_list")
async def back_to_faq_list(callback: CallbackQuery, state: FSMContext):
    """Вернуться к списку вопросов"""
    await state.clear()
    await show_faq_list(callback, state)


@router.callback_query(F.data == "faq_back_to_mode")
async def back_to_mode_selection(callback: CallbackQuery, state: FSMContext):
    """Вернуться к выбору режима FAQ"""
    await callback.answer()
    await state.clear()
    
    text = """
🗳 <b>О выборах и референдумах</b>

Выберите удобный для вас способ получения информации:

📋 <b>Часто задаваемые вопросы</b>
   Готовые ответы на популярные вопросы

🤖 <b>Спросить у чат-бота</b>
   Задайте любой вопрос, и я найду ответ в базе знаний
"""
    
    await callback.message.edit_text(
        text,
        reply_markup=get_faq_mode_keyboard(),
        parse_mode="HTML"
    )


# ========== УТОЧНЕНИЕ ЧЕРЕЗ ИИ ==========

@router.callback_query(F.data == "faq_clarify_ai")
async def clarify_with_ai(callback: CallbackQuery, state: FSMContext):
    """Уточнить ответ через чат-бота"""
    await callback.answer()
    
    data = await state.get_data()
    current_question = data.get('current_question')
    current_answer = data.get('current_answer')
    
    if not current_question:
        await callback.answer("❌ Вопрос не найден", show_alert=True)
        return
    
    await state.set_state(FAQState.waiting_for_clarification)
    
    text = f"""
💬 <b>Уточнение ответа через ИИ</b>

<b>Базовый ответ:</b>
{current_answer}

━━━━━━━━━━━━━━━━━━━━

Задайте ваш уточняющий вопрос, и я постараюсь дать более детальный ответ, используя всю базу знаний.

<i>Например:</i>
• Расскажите подробнее про документы
• Что делать, если я потерял паспорт?
• Можно ли голосовать за границей?
"""
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer(
        "👇 Напишите ваш вопрос:",
        reply_markup=get_back_button()
    )


@router.message(FAQState.waiting_for_clarification, F.text)
async def handle_clarification_question(message: Message, state: FSMContext):
    """Обработка уточняющего вопроса через RAG"""
    
    # Проверяем на команду возврата
    if message.text in ["🔙 Главное меню", "◀️ Назад"]:
        await state.clear()
        await message.answer(
            "Вы вернулись в главное меню.",
            reply_markup=get_main_menu()
        )
        return
    
    # Получаем пользователя
    user = await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    
    question = message.text
    
    # Отправляем сообщение о обработке
    processing_msg = await message.answer("🤔 Ищу ответ в базе знаний...")
    
    try:
        # Получаем RAG систему
        vector_store, llm_client = get_rag_system()
        
        # Ищем релевантные документы
        relevant_docs = vector_store.search(question, n_results=5)
        
        if not relevant_docs:
            answer = """
Извините, я не нашел дополнительной информации по вашему вопросу в базе знаний. 

Вы можете:
• Переформулировать вопрос
• Обратиться в избирательную комиссию вашего региона
• Посетить официальный сайт ЦИК России: http://www.cikrf.ru

Или выберите другой раздел в меню.
"""
        else:
            # Генерируем ответ с помощью LLM
            answer = llm_client.generate_faq_answer(question, relevant_docs)
        
        # Удаляем сообщение о обработке
        await processing_msg.delete()
        
        # Отправляем ответ
        await message.answer(answer, parse_mode="HTML")
        
        # Сохраняем в базу данных
        await save_message(user.id, question, answer)
        
        # Предлагаем продолжить
        await message.answer(
            "Хотите задать еще вопрос или вернуться в меню?",
            reply_markup=get_back_button()
        )
    
    except Exception as e:
        logger.error(f"Ошибка при обработке вопроса: {e}")
        await processing_msg.delete()
        await message.answer(
            "Извините, произошла ошибка при обработке вашего вопроса. Пожалуйста, попробуйте позже.",
            reply_markup=get_back_button()
        )


# ========== РЕЖИМ 2: СВОБОДНЫЕ ВОПРОСЫ К ИИ ==========

@router.callback_query(F.data == "faq_ask_ai")
async def ask_ai_mode(callback: CallbackQuery, state: FSMContext):
    """Режим свободных вопросов к чат-боту"""
    await callback.answer()
    
    await state.set_state(FAQState.waiting_for_question)
    
    text = """
🤖 <b>Спросить у чат-бота</b>

Задайте любой вопрос о выборах и избирательном праве, и я постараюсь найти ответ в базе знаний.

<b>Примеры вопросов:</b>
• Сколько лет нужно для голосования?
• Какие документы нужны для участия?
• Как голосовать не по месту прописки?
• Можно ли голосовать досрочно?
• Что такое открепительное удостоверение?
• Какие права есть у наблюдателя?
"""
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer(
        "👇 Напишите ваш вопрос:",
        reply_markup=get_back_button()
    )


@router.message(FAQState.waiting_for_question, F.text)
async def handle_ai_question(message: Message, state: FSMContext):
    """Обработка любого вопроса пользователя через RAG"""
    
    # Проверяем на команду возврата
    if message.text in ["🔙 Главное меню", "◀️ Назад"]:
        await state.clear()
        await message.answer(
            "Вы вернулись в главное меню.",
            reply_markup=get_main_menu()
        )
        return
    
    # Получаем пользователя
    user = await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    
    question = message.text
    
    # Отправляем сообщение о обработке
    processing_msg = await message.answer("🤔 Ищу ответ в базе знаний...")
    
    try:
        # Получаем RAG систему
        vector_store, llm_client = get_rag_system()
        
        # Ищем релевантные документы
        relevant_docs = vector_store.search(question, n_results=5)
        
        if not relevant_docs:
            answer = """
Извините, я не нашел информации по вашему вопросу в базе знаний. 

Вы можете:
• Переформулировать вопрос
• Обратиться в избирательную комиссию вашего региона
• Посетить официальный сайт ЦИК России: http://www.cikrf.ru

Или выберите другой раздел в меню.
"""
        else:
            # Генерируем ответ с помощью LLM
            answer = llm_client.generate_faq_answer(question, relevant_docs)
        
        # Удаляем сообщение о обработке
        await processing_msg.delete()
        
        # Отправляем ответ
        await message.answer(answer, parse_mode="HTML")
        
        # Сохраняем в базу данных
        await save_message(user.id, question, answer)
        
        # Предлагаем продолжить
        await message.answer(
            "Хотите задать еще вопрос или вернуться в меню?",
            reply_markup=get_back_button()
        )
    
    except Exception as e:
        logger.error(f"Ошибка при обработке вопроса: {e}")
        await processing_msg.delete()
        await message.answer(
            "Извините, произошла ошибка при обработке вашего вопроса. Пожалуйста, попробуйте позже.",
            reply_markup=get_back_button()
        )


# ========== ВОЗВРАТ В ГЛАВНОЕ МЕНЮ ==========

@router.callback_query(F.data == "back_to_main")
async def back_to_main_menu(callback: CallbackQuery, state: FSMContext):
    """Вернуться в главное меню"""
    await callback.answer()
    await state.clear()
    
    await callback.message.delete()
    await callback.message.answer(
        "Вы вернулись в главное меню. Выберите интересующий раздел:",
        reply_markup=get_main_menu()
    )
