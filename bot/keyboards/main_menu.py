"""
Главное меню и клавиатуры бота
"""
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


def get_main_menu() -> ReplyKeyboardMarkup:
    """Получить главное меню"""
    keyboard = [
        [
            KeyboardButton(text="🗳 О выборах и референдумах"),
            KeyboardButton(text="📅 Ближайшие выборы"),
        ],
        [
            KeyboardButton(text="📍 Найти избирательный участок"),
            KeyboardButton(text="📘 Справочник избирателя"),
        ],
        [
            KeyboardButton(text="🧠 Викторина"),
            KeyboardButton(text="❓ Мифы о выборах"),
        ],
        [
            KeyboardButton(text="💬 Задать вопрос / Обратная связь"),
        ],
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_back_button() -> ReplyKeyboardMarkup:
    """Получить кнопку "Назад" """
    keyboard = [[KeyboardButton(text="🔙 Главное меню")]]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def get_rating_keyboard() -> InlineKeyboardMarkup:
    """Получить клавиатуру для оценки"""
    buttons = [
        [
            InlineKeyboardButton(text="⭐️", callback_data="rating_1"),
            InlineKeyboardButton(text="⭐️⭐️", callback_data="rating_2"),
            InlineKeyboardButton(text="⭐️⭐️⭐️", callback_data="rating_3"),
        ],
        [
            InlineKeyboardButton(text="⭐️⭐️⭐️⭐️", callback_data="rating_4"),
            InlineKeyboardButton(text="⭐️⭐️⭐️⭐️⭐️", callback_data="rating_5"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_quiz_answer_keyboard(answers: list) -> InlineKeyboardMarkup:
    """
    Получить клавиатуру для ответов на вопрос викторины
    
    Args:
        answers: Список вариантов ответов
        
    Returns:
        Inline клавиатура с вариантами ответов
    """
    buttons = []
    for i, answer in enumerate(answers):
        buttons.append([InlineKeyboardButton(
            text=f"{chr(65 + i)}) {answer}",
            callback_data=f"quiz_answer_{i}"
        )])
    
    buttons.append([InlineKeyboardButton(text="❌ Завершить викторину", callback_data="quiz_exit")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_faq_mode_keyboard() -> InlineKeyboardMarkup:
    """Получить клавиатуру выбора режима FAQ"""
    buttons = [
        [InlineKeyboardButton(text="📋 Часто задаваемые вопросы", callback_data="faq_list")],
        [InlineKeyboardButton(text="🤖 Спросить у чат-бота", callback_data="faq_ask_ai")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_faq_questions_keyboard(questions: list) -> InlineKeyboardMarkup:
    """
    Получить клавиатуру со списком вопросов из FAQ
    
    Args:
        questions: Список вопросов из faq.json
        
    Returns:
        Inline клавиатура с вопросами
    """
    buttons = []
    for q in questions:
        # Обрезаем длинные вопросы для отображения в кнопке
        question_text = q['question']
        if len(question_text) > 50:
            question_text = question_text[:47] + "..."
        
        buttons.append([InlineKeyboardButton(
            text=question_text,
            callback_data=f"faq_q_{q['id']}"
        )])
    
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="faq_back_to_mode")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_faq_answer_keyboard() -> InlineKeyboardMarkup:
    """Получить клавиатуру для ответа FAQ"""
    buttons = [
        [InlineKeyboardButton(text="💬 Уточнить через ИИ", callback_data="faq_clarify_ai")],
        [InlineKeyboardButton(text="🔙 Назад к FAQ", callback_data="faq_back_to_list")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_myths_categories_keyboard() -> InlineKeyboardMarkup:
    """Получить клавиатуру с категориями мифов"""
    buttons = [
        [InlineKeyboardButton(text="🗳️ Мифы о процессе", callback_data="myths_process")],
        [InlineKeyboardButton(text="📊 Мифы о подсчете голосов", callback_data="myths_counting")],
        [InlineKeyboardButton(text="👥 Мифы об участии", callback_data="myths_participation")],
        [InlineKeyboardButton(text="📜 Все мифы", callback_data="myths_all")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_handbook_section_keyboard(section: str) -> InlineKeyboardMarkup:
    """
    Получить клавиатуру для раздела справочника с возможностью задать вопрос
    
    Args:
        section: Код раздела (rights, duties, liability, appeals)
    """
    buttons = [
        [InlineKeyboardButton(text="💬 Задать вопрос по теме", callback_data=f"handbook_ask_{section}")],
        [InlineKeyboardButton(text="🔙 Назад к справочнику", callback_data="handbook_back_to_menu")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)



