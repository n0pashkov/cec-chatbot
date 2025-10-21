"""
Функции для работы с базой данных
"""
import logging
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select

from .models import Base, User, Message, QuizResult, Feedback
from config import settings

logger = logging.getLogger(__name__)

# Создаем асинхронный движок
engine = create_async_engine(
    settings.database_url,
    echo=False,
)

# Создаем фабрику сессий
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """Инициализация базы данных"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("База данных инициализирована")


async def get_session() -> AsyncSession:
    """Получить сессию базы данных"""
    async with AsyncSessionLocal() as session:
        yield session


async def get_or_create_user(
    telegram_id: int,
    username: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
) -> User:
    """Получить или создать пользователя"""
    async with AsyncSessionLocal() as session:
        # Проверяем, существует ли пользователь
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()
        
        if user is None:
            # Создаем нового пользователя
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            logger.info(f"Создан новый пользователь: {telegram_id}")
        else:
            # Обновляем данные существующего пользователя
            if username and user.username != username:
                user.username = username
            if first_name and user.first_name != first_name:
                user.first_name = first_name
            if last_name and user.last_name != last_name:
                user.last_name = last_name
            await session.commit()
            await session.refresh(user)
        
        return user


async def save_message(
    user_id: int,
    message_text: str,
    bot_response: Optional[str] = None,
) -> Message:
    """Сохранить сообщение в базе данных"""
    async with AsyncSessionLocal() as session:
        message = Message(
            user_id=user_id,
            message_text=message_text,
            bot_response=bot_response,
        )
        session.add(message)
        await session.commit()
        await session.refresh(message)
        return message


async def save_quiz_result(
    user_id: int,
    score: int,
    total_questions: int,
) -> QuizResult:
    """Сохранить результат викторины"""
    async with AsyncSessionLocal() as session:
        result = QuizResult(
            user_id=user_id,
            score=score,
            total_questions=total_questions,
        )
        session.add(result)
        await session.commit()
        await session.refresh(result)
        logger.info(f"Сохранен результат викторины: user_id={user_id}, score={score}/{total_questions}")
        return result


async def save_feedback(
    user_id: int,
    message: str,
    rating: Optional[int] = None,
) -> Feedback:
    """Сохранить обратную связь"""
    async with AsyncSessionLocal() as session:
        feedback = Feedback(
            user_id=user_id,
            message=message,
            rating=rating,
        )
        session.add(feedback)
        await session.commit()
        await session.refresh(feedback)
        logger.info(f"Сохранена обратная связь: user_id={user_id}, rating={rating}")
        return feedback


async def get_user_stats(telegram_id: int) -> dict:
    """Получить статистику пользователя"""
    async with AsyncSessionLocal() as session:
        # Получаем пользователя
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()
        
        if user is None:
            return {}
        
        # Получаем количество викторин
        quiz_count_result = await session.execute(
            select(QuizResult).where(QuizResult.user_id == user.id)
        )
        quiz_results = quiz_count_result.scalars().all()
        
        # Получаем количество сообщений
        message_count_result = await session.execute(
            select(Message).where(Message.user_id == user.id)
        )
        messages = message_count_result.scalars().all()
        
        return {
            "quiz_count": len(quiz_results),
            "message_count": len(messages),
            "best_quiz_score": max([r.score for r in quiz_results]) if quiz_results else 0,
            "avg_quiz_score": sum([r.score for r in quiz_results]) / len(quiz_results) if quiz_results else 0,
        }




