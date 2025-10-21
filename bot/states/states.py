"""
FSM состояния для различных сценариев бота
"""
from aiogram.fsm.state import State, StatesGroup


class PollingStationSearch(StatesGroup):
    """Состояния для поиска избирательного участка"""
    waiting_for_address = State()


class FeedbackForm(StatesGroup):
    """Состояния для формы обратной связи"""
    waiting_for_message = State()
    waiting_for_rating = State()


class QuizState(StatesGroup):
    """Состояния для викторины"""
    answering = State()


class FAQState(StatesGroup):
    """Состояния для FAQ"""
    waiting_for_question = State()
    waiting_for_clarification = State()
    viewing_answer = State()


class HandbookState(StatesGroup):
    """Состояния для справочника избирателя"""
    waiting_for_question = State()  # Ожидание вопроса по теме раздела



