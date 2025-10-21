"""
Обработчик справочника избирателя
Поддерживает просмотр информации и уточняющие вопросы через LLM
"""
import logging
from aiogram import Router, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_back_button, get_handbook_section_keyboard, get_main_menu
from bot.states import HandbookState
from rag import VectorStore, LLMClient
from database import save_message, get_or_create_user

logger = logging.getLogger(__name__)

router = Router()

# Инициализируем RAG систему (будет создан один раз)
vector_store = None
llm_client = None


def get_rag_system():
    """Получить RAG систему (ленивая инициализация)"""
    global vector_store, llm_client
    
    if vector_store is None:
        vector_store = VectorStore()
    
    if llm_client is None:
        llm_client = LLMClient()
    
    return vector_store, llm_client


def get_handbook_menu() -> InlineKeyboardMarkup:
    """Получить меню справочника"""
    buttons = [
        [InlineKeyboardButton(text="⚖️ Права избирателей", callback_data="handbook_rights")],
        [InlineKeyboardButton(text="📋 Обязанности избирателей", callback_data="handbook_duties")],
        [InlineKeyboardButton(text="⚠️ Ответственность за нарушения", callback_data="handbook_liability")],
        [InlineKeyboardButton(text="📝 Порядок обжалования нарушений", callback_data="handbook_appeals")],
        [InlineKeyboardButton(text="🤖 Задать свой вопрос о правах", callback_data="handbook_ask_custom")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.message(F.text == "📘 Справочник избирателя")
async def handbook_menu(message: Message, state: FSMContext):
    """Главное меню справочника"""
    await state.clear()  # Очистить предыдущее состояние
    
    text = """
📚 <b>Справочник избирателя</b>

Здесь вы найдете важную информацию о правах, обязанностях и ответственности избирателей.

Выберите интересующий раздел:

💡 <i>В каждом разделе вы можете задать уточняющий вопрос, и я найду ответ в базе знаний.</i>
"""
    
    await message.answer(
        text,
        reply_markup=get_handbook_menu(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "handbook_rights")
async def handbook_rights(callback: CallbackQuery):
    """Права избирателей"""
    await callback.answer()
    
    text = """
⚖️ <b>Избирательные права граждан</b>

В соответствии с Конституцией РФ и избирательным законодательством, граждане России имеют право:

<b>1. Активное избирательное право</b>
• Участвовать в выборах депутатов и выборных должностных лиц
• Голосовать на референдумах
• Право голоса возникает с 18 лет

<b>2. Пассивное избирательное право</b>
• Быть избранным в органы государственной власти и местного самоуправления
• Возраст и условия устанавливаются законом для разных уровней власти

<b>3. Дополнительные права:</b>

📋 <b>Получение информации:</b>
• О выборах и референдумах
• О кандидатах и избирательных объединениях
• О порядке и месте голосования

🗳️ <b>Участие в процессе:</b>
• Наблюдение за ходом голосования
• Участие в предвыборной агитации
• Обжалование нарушений

✍️ <b>Голосование:</b>
• Голосовать лично (голосование за других запрещено)
• Голосовать тайно (контроль за волеизъявлением запрещен)
• Участвовать в досрочном голосовании
• Голосовать по открепительному удостоверению

<b>Важно:</b> Участие в выборах является добровольным. Никто не может принудить гражданина к участию или неучастию в выборах.

━━━━━━━━━━━━━━━━━━━━
💡 <i>Есть вопрос по правам избирателей? Задайте его, и я дам подробный ответ!</i>
"""
    
    await callback.message.edit_text(
        text, 
        parse_mode="HTML",
        reply_markup=get_handbook_section_keyboard("rights")
    )


@router.callback_query(F.data == "handbook_duties")
async def handbook_duties(callback: CallbackQuery):
    """Обязанности избирателей"""
    await callback.answer()
    
    text = """
📋 <b>Обязанности избирателей</b>

Избирательное законодательство РФ не устанавливает юридических обязанностей для избирателей участвовать в выборах. Однако существуют <b>моральные обязанности</b> ответственного гражданина:

<b>Гражданская ответственность:</b>

1️⃣ <b>Осознанное участие</b>
• Ознакомиться с программами кандидатов
• Изучить информацию о выборах
• Принять взвешенное решение

2️⃣ <b>Соблюдение правил</b>
• Следовать процедуре голосования
• Не нарушать порядок на участке
• Уважать права других избирателей

3️⃣ <b>Активная гражданская позиция</b>
• Участвовать в выборах
• Выражать свою волю
• Влиять на политику страны

<b>Что НЕЛЬЗЯ делать:</b>

❌ Голосовать вместо другого лица
❌ Препятствовать свободному волеизъявлению
❌ Проводить агитацию в день голосования и в помещении для голосования
❌ Фотографировать бюллетень (нарушение тайны голосования)
❌ Выносить бюллетень за пределы участка
❌ Подкупать избирателей или продавать свой голос

<b>Помните:</b> Ваш голос - это ваша ответственность за будущее страны!

━━━━━━━━━━━━━━━━━━━━
💡 <i>Есть вопрос об обязанностях избирателей? Задайте его!</i>
"""
    
    await callback.message.edit_text(
        text, 
        parse_mode="HTML",
        reply_markup=get_handbook_section_keyboard("duties")
    )


@router.callback_query(F.data == "handbook_liability")
async def handbook_liability(callback: CallbackQuery):
    """Ответственность за нарушения"""
    await callback.answer()
    
    text = """
⚠️ <b>Ответственность за нарушение избирательного законодательства</b>

За нарушение избирательных прав граждан предусмотрена различная ответственность:

<b>1. Административная ответственность (КоАП РФ)</b>

💰 <b>Штрафы за:</b>
• Подкуп избирателей: до 50 000 руб.
• Незаконную агитацию: до 30 000 руб.
• Нарушение порядка финансирования: до 100 000 руб.
• Воспрепятствование работе комиссии: до 30 000 руб.

<b>2. Уголовная ответственность (УК РФ)</b>

⚖️ <b>Наказание за:</b>
• Воспрепятствование осуществлению избирательных прав (ст. 141)
• Фальсификация избирательных документов (ст. 142)
• Фальсификация итогов голосования (ст. 142.1)
• Незаконное финансирование (ст. 141.1)

<i>Наказание может включать штрафы, исправительные работы, ограничение свободы или лишение свободы.</i>

<b>3. Дисциплинарная ответственность</b>

Для членов избирательных комиссий и должностных лиц:
• Увольнение
• Выговор
• Отстранение от должности

<b>Как сообщить о нарушении:</b>

📞 Горячая линия ЦИК: 8-800-200-00-20
🌐 Сайт ЦИК России: www.cikrf.ru
👮 В полицию: 112
⚖️ В прокуратуру
📧 В избирательную комиссию

<b>Важно:</b> Любое нарушение избирательных прав должно быть пресечено и наказано в соответствии с законом!

━━━━━━━━━━━━━━━━━━━━
💡 <i>Есть вопрос об ответственности? Задайте его!</i>
"""
    
    await callback.message.edit_text(
        text, 
        parse_mode="HTML",
        reply_markup=get_handbook_section_keyboard("liability")
    )


@router.callback_query(F.data == "handbook_appeals")
async def handbook_appeals(callback: CallbackQuery):
    """Порядок обжалования нарушений"""
    await callback.answer()
    
    text = """
📝 <b>Порядок обжалования нарушений избирательных прав</b>

Если вы столкнулись с нарушением избирательного законодательства, вы можете:

<b>1. Обжалование в избирательную комиссию</b>

📋 <b>Куда обращаться:</b>
• В комиссию вышестоящего уровня
• В территориальную или окружную комиссию
• В ЦИК России

📞 <b>ЦИК России:</b>
• Сайт: http://www.cikrf.ru
• Горячая линия: 8-800-200-00-20 (круглосуточно, бесплатно)
• Email: info@cikrf.ru

⏱ <b>Сроки рассмотрения:</b>
• Жалоба должна быть рассмотрена в течение 3 дней
• В день голосования - немедленно

<b>2. Обжалование в суд</b>

⚖️ <b>Судебный порядок:</b>
• Решения избирательных комиссий можно обжаловать в суде
• Обращение в суд не требует предварительного обращения в комиссию
• Иск подается по месту нахождения комиссии

⏱ <b>Сроки:</b>
• Обжалование решения комиссии: 10 дней с момента принятия
• Во время избирательной кампании: 5 дней
• Решение суда должно быть принято незамедлительно

<b>3. Обращение в правоохранительные органы</b>

👮 <b>Полиция:</b>
• Телефон: 112
• При наличии признаков преступления

⚖️ <b>Прокуратура:</b>
• Телефон доверия: 8-800-700-70-28
• Сайт: genproc.gov.ru
• Для надзора за соблюдением законности

<b>4. Что должна содержать жалоба:</b>

📄 <b>Обязательные элементы:</b>
• ФИО и адрес заявителя
• Описание нарушения
• Доказательства (если есть)
• Требования
• Дата и подпись

💡 <b>Рекомендации:</b>
• Фиксируйте нарушения (фото, видео, свидетели)
• Сохраняйте документы
• Делайте копии всех обращений
• Требуйте письменного ответа

<b>Важно:</b> Нарушение избирательных прав - это серьезное правонарушение. Не бойтесь защищать свои права!

━━━━━━━━━━━━━━━━━━━━
💡 <i>Есть вопрос о порядке обжалования? Задайте его!</i>
"""
    
    await callback.message.edit_text(
        text, 
        parse_mode="HTML",
        reply_markup=get_handbook_section_keyboard("appeals")
    )


# ========== СВОБОДНЫЕ ВОПРОСЫ К LLM ==========

@router.callback_query(F.data == "handbook_ask_custom")
async def handbook_ask_custom_question(callback: CallbackQuery, state: FSMContext):
    """Режим свободных вопросов о правах избирателя"""
    await callback.answer()
    
    # Устанавливаем общий контекст справочника
    await state.update_data(
        handbook_section="general", 
        handbook_section_name="избирательное право и права избирателей"
    )
    await state.set_state(HandbookState.waiting_for_question)
    
    text = """
🤖 <b>Задать свой вопрос о правах избирателя</b>

Задайте любой вопрос об избирательном праве, правах избирателей, порядке голосования или других аспектах избирательного процесса.

Я найду ответ в базе знаний и дам вам подробную информацию.

<b>Примеры вопросов:</b>
• Как проголосовать, если я нахожусь в другом городе?
• С какого возраста можно голосовать?
• Какие документы нужны для участия в выборах?
• Можно ли проголосовать досрочно?
• Что делать, если меня не включили в список избирателей?
• Имею ли я право присутствовать при подсчете голосов?
• Как стать наблюдателем на выборах?
• Какие есть способы голосования?

👇 <i>Напишите ваш вопрос ниже:</i>
"""
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer(
        "👇 Напишите ваш вопрос:",
        reply_markup=get_back_button()
    )


# ========== ОБРАБОТЧИКИ УТОЧНЯЮЩИХ ВОПРОСОВ ==========

# Словарь названий разделов для контекста
SECTION_NAMES = {
    "rights": "права избирателей",
    "duties": "обязанности избирателей",
    "liability": "ответственность за нарушение избирательного законодательства",
    "appeals": "порядок обжалования нарушений избирательных прав"
}


@router.callback_query(F.data.startswith("handbook_ask_"))
async def handbook_ask_question(callback: CallbackQuery, state: FSMContext):
    """Инициировать режим вопросов по разделу справочника"""
    await callback.answer()
    
    # Получаем код раздела (rights, duties, liability, appeals)
    section = callback.data.replace("handbook_ask_", "")
    
    # Пропускаем, если это custom вопрос (он обрабатывается отдельно)
    if section == "custom":
        return
    
    section_name = SECTION_NAMES.get(section, "справочника")
    
    # Сохраняем контекст раздела
    await state.update_data(handbook_section=section, handbook_section_name=section_name)
    await state.set_state(HandbookState.waiting_for_question)
    
    text = f"""
💬 <b>Вопрос по теме: {section_name}</b>

Задайте ваш вопрос, и я постараюсь дать детальный ответ на основе базы знаний об избирательном праве.

<b>Примеры вопросов:</b>
• Как можно проголосовать не по месту прописки?
• Что делать, если меня не включили в список избирателей?
• Какие документы нужны для голосования?
• Можно ли обжаловать решение избирательной комиссии?
• Какая ответственность за подкуп избирателей?

👇 <i>Напишите ваш вопрос ниже:</i>
"""
    
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.message.answer(
        "👇 Напишите ваш вопрос:",
        reply_markup=get_back_button()
    )


@router.message(HandbookState.waiting_for_question, F.text)
async def handle_handbook_question(message: Message, state: FSMContext):
    """Обработка вопроса пользователя по разделу справочника"""
    
    # Проверяем на команду возврата
    if message.text in ["🔙 Главное меню", "◀️ Назад"]:
        await state.clear()
        await message.answer(
            "Вы вернулись в главное меню.",
            reply_markup=get_main_menu()
        )
        return
    
    # Получаем данные из состояния
    data = await state.get_data()
    section_name = data.get('handbook_section_name', 'справочника')
    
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
        
        # Формируем расширенный запрос с контекстом раздела
        contextual_query = f"{section_name}: {question}"
        
        # Ищем релевантные документы
        relevant_docs = vector_store.search(contextual_query, n_results=5)
        
        if not relevant_docs:
            answer = f"""
К сожалению, я не нашел информации по вашему вопросу о теме "{section_name}" в базе знаний. 

Вы можете:
• Переформулировать вопрос
• Обратиться в избирательную комиссию вашего региона
• Посетить официальный сайт ЦИК России: http://www.cikrf.ru
• Позвонить на горячую линию ЦИК: 8-800-200-00-20

Или вернитесь в главное меню для выбора другого раздела.
"""
        else:
            # Генерируем ответ с помощью LLM
            # Используем специальный промпт для справочника
            system_prompt = f"""Ты - виртуальный консультант по избирательному праву. 
Отвечаешь на вопросы в рамках раздела справочника "{section_name}".
Используй только информацию из контекста. Отвечай четко, структурированно и информативно.
Если в контексте нет ответа, честно об этом скажи."""
            
            answer = llm_client.generate_answer(question, relevant_docs, system_prompt)
        
        # Удаляем сообщение о обработке
        await processing_msg.delete()
        
        # Отправляем ответ
        await message.answer(
            f"💡 <b>Ответ на ваш вопрос:</b>\n\n{answer}",
            parse_mode="HTML"
        )
        
        # Сохраняем в базу данных
        await save_message(user.id, question, answer)
        
        # Предлагаем продолжить
        await message.answer(
            "Хотите задать еще вопрос или вернуться в меню?",
            reply_markup=get_back_button()
        )
    
    except Exception as e:
        logger.error(f"Ошибка при обработке вопроса из справочника: {e}")
        await processing_msg.delete()
        await message.answer(
            "Извините, произошла ошибка при обработке вашего вопроса. Пожалуйста, попробуйте позже.",
            reply_markup=get_back_button()
        )


@router.callback_query(F.data == "handbook_back_to_menu")
async def handbook_back_to_menu(callback: CallbackQuery, state: FSMContext):
    """Вернуться к меню справочника"""
    await callback.answer()
    await state.clear()
    
    text = """
📚 <b>Справочник избирателя</b>

Здесь вы найдете важную информацию о правах, обязанностях и ответственности избирателей.

Выберите интересующий раздел:

💡 <i>В каждом разделе вы можете задать уточняющий вопрос, и я найду ответ в базе знаний.</i>
"""
    
    await callback.message.edit_text(
        text,
        reply_markup=get_handbook_menu(),
        parse_mode="HTML"
    )


