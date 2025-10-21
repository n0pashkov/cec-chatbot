"""
Обработчики команд и сообщений
"""
from .start import router as start_router
from .faq import router as faq_router
from .elections import router as elections_router
from .polling_station import router as polling_station_router
from .quiz import router as quiz_router
from .myths import router as myths_router
from .handbook import router as handbook_router
from .feedback import router as feedback_router

__all__ = [
    "start_router",
    "faq_router",
    "elections_router",
    "polling_station_router",
    "quiz_router",
    "myths_router",
    "handbook_router",
    "feedback_router",
]




