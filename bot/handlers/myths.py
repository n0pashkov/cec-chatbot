"""
Обработчик раздела "Мифы о выборах"
"""
import logging
import json
import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from bot.keyboards import get_myths_categories_keyboard, get_back_button
from rag import VectorStore, LLMClient

logger = logging.getLogger(__name__)

router = Router()

# Инициализация RAG системы (ленивая)
vector_store = None
llm_client = None


def get_rag_system():
    """Получить RAG систему"""
    global vector_store, llm_client
    
    if vector_store is None:
        vector_store = VectorStore()
    
    if llm_client is None:
        llm_client = LLMClient()
    
    return vector_store, llm_client


def load_myths_data():
    """Загрузить данные о мифах из JSON файла"""
    data_path = "data/myths.json"
    
    if not os.path.exists(data_path):
        return {"myths": []}
    
    try:
        with open(data_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Ошибка при загрузке мифов: {e}")
        return {"myths": []}


@router.message(F.text == "❓ Мифы о выборах")
async def myths_menu(message: Message):
    """Главное меню мифов"""
    text = """
❓ <b>Мифы о выборах</b>

В этом разделе мы развенчиваем распространенные мифы и заблуждения о выборах, предоставляя достоверную информацию и факты.

Выберите категорию:
"""
    
    await message.answer(
        text,
        reply_markup=get_myths_categories_keyboard(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "myths_process")
async def myths_process(callback: CallbackQuery):
    """Мифы о процессе"""
    await callback.answer()
    
    myths_data = load_myths_data()
    category_myths = [m for m in myths_data.get("myths", []) if m.get("category") == "process"]
    
    if not category_myths:
        text = "В этой категории пока нет мифов."
    else:
        text = "<b>🗳️ Мифы о процессе голосования:</b>\n\n"
        for myth in category_myths:
            text += f"❌ <b>Миф:</b> {myth['myth']}\n"
            text += f"✅ <b>Правда:</b> {myth['truth']}\n"
            
            if myth.get('explanation'):
                text += f"💡 {myth['explanation']}\n"
            
            text += "\n" + "─" * 30 + "\n\n"
    
    await callback.message.edit_text(text, parse_mode="HTML")


@router.callback_query(F.data == "myths_counting")
async def myths_counting(callback: CallbackQuery):
    """Мифы о подсчете голосов"""
    await callback.answer()
    
    myths_data = load_myths_data()
    category_myths = [m for m in myths_data.get("myths", []) if m.get("category") == "counting"]
    
    if not category_myths:
        text = "В этой категории пока нет мифов."
    else:
        text = "<b>📊 Мифы о подсчете голосов:</b>\n\n"
        for myth in category_myths:
            text += f"❌ <b>Миф:</b> {myth['myth']}\n"
            text += f"✅ <b>Правда:</b> {myth['truth']}\n"
            
            if myth.get('explanation'):
                text += f"💡 {myth['explanation']}\n"
            
            text += "\n" + "─" * 30 + "\n\n"
    
    await callback.message.edit_text(text, parse_mode="HTML")


@router.callback_query(F.data == "myths_participation")
async def myths_participation(callback: CallbackQuery):
    """Мифы об участии"""
    await callback.answer()
    
    myths_data = load_myths_data()
    category_myths = [m for m in myths_data.get("myths", []) if m.get("category") == "participation"]
    
    if not category_myths:
        text = "В этой категории пока нет мифов."
    else:
        text = "<b>👥 Мифы об участии в выборах:</b>\n\n"
        for myth in category_myths:
            text += f"❌ <b>Миф:</b> {myth['myth']}\n"
            text += f"✅ <b>Правда:</b> {myth['truth']}\n"
            
            if myth.get('explanation'):
                text += f"💡 {myth['explanation']}\n"
            
            text += "\n" + "─" * 30 + "\n\n"
    
    await callback.message.edit_text(text, parse_mode="HTML")


@router.callback_query(F.data == "myths_all")
async def myths_all(callback: CallbackQuery):
    """Все мифы"""
    await callback.answer()
    
    myths_data = load_myths_data()
    all_myths = myths_data.get("myths", [])
    
    if not all_myths:
        text = """
💬 <b>Мифы о выборах</b>

База мифов временно недоступна. Пожалуйста, попробуйте позже.

Вы также можете задать свой вопрос в разделе FAQ.
"""
    else:
        text = "<b>📜 Все мифы о выборах:</b>\n\n"
        
        for i, myth in enumerate(all_myths[:10], 1):  # Показываем максимум 10
            text += f"{i}. ❌ <b>{myth['myth']}</b>\n"
            text += f"   ✅ {myth['truth']}\n\n"
        
        if len(all_myths) > 10:
            text += f"... и еще {len(all_myths) - 10} мифов в разных категориях.\n"
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer(
        "Выберите раздел:",
        reply_markup=get_back_button()
    )




