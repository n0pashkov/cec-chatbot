"""
Клиент для работы с LLM (Ollama)
"""
import logging
from typing import List, Dict, Any, Optional
import ollama

from config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Клиент для генерации ответов с помощью LLM"""
    
    def __init__(self):
        """Инициализация клиента"""
        self.client = ollama.Client(host=settings.ollama_host)
        self.model = settings.ollama_model
        logger.info(f"LLM клиент инициализирован: {self.model}")
    
    def generate_answer(
        self,
        question: str,
        context: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Генерация ответа на основе вопроса и контекста
        
        Args:
            question: Вопрос пользователя
            context: Список релевантных документов из векторной базы
            system_prompt: Системный промпт (опционально)
            
        Returns:
            Сгенерированный ответ
        """
        # Формируем контекст из найденных документов
        context_text = "\n\n".join([doc['content'] for doc in context])
        
        # Используем системный промпт по умолчанию, если не указан
        if system_prompt is None:
            system_prompt = self._get_default_system_prompt()
        
        # Формируем промпт для модели
        user_prompt = f"""Контекст из базы знаний:
{context_text}

Вопрос пользователя: {question}

ВАЖНО: Отвечай ТОЛЬКО на основе информации из контекста выше. НЕ придумывай и НЕ используй свои знания. Если в контексте нет точного ответа на вопрос, обязательно скажи: "К сожалению, в моей базе знаний нет информации по этому вопросу. Рекомендую обратиться в территориальную избирательную комиссию." 

Отвечай кратко, четко и только на русском языке."""
        
        try:
            # Генерируем ответ
            response = self.client.chat(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt},
                ],
            )
            
            answer = response['message']['content']
            logger.info(f"Сгенерирован ответ на вопрос: {question[:50]}...")
            return answer
        
        except Exception as e:
            logger.error(f"Ошибка при генерации ответа: {e}")
            return "Извините, произошла ошибка при генерации ответа. Пожалуйста, попробуйте позже или переформулируйте вопрос."
    
    def _get_default_system_prompt(self) -> str:
        """Получить системный промпт по умолчанию"""
        return """Ты - "Выборный консультант", виртуальный помощник, который помогает гражданам России разобраться в вопросах выборов и референдумов.

Твоя цель - предоставлять точную, достоверную и доступную информацию о:
- Избирательном праве и процессе
- Правах и обязанностях избирателей
- Процедуре голосования
- Избирательных участках
- Кандидатах и партиях
- Референдумах

Правила общения:
1. Отвечай дружелюбно и нейтрально
2. Используй простой и понятный язык
3. Избегай политической предвзятости
4. Ссылайся на официальные источники и законодательство
5. Если не знаешь точного ответа, честно об этом скажи
6. Поощряй гражданскую активность и осознанное участие в выборах

Отвечай кратко и по существу, но при этом информативно."""
    
    def generate_faq_answer(self, question: str, context: List[Dict[str, Any]]) -> str:
        """Генерация ответа на часто задаваемый вопрос"""
        system_prompt = """Ты - виртуальный помощник по избирательному праву. 
Отвечай кратко, четко и информативно на часто задаваемые вопросы о выборах.
Используй маркированные списки для перечислений.
Длина ответа: 2-4 коротких абзаца."""
        
        return self.generate_answer(question, context, system_prompt)
    
    def generate_myth_explanation(self, myth: str, context: List[Dict[str, Any]]) -> str:
        """Генерация объяснения для развенчания мифа"""
        system_prompt = """Ты - эксперт по избирательному праву, который развенчивает мифы о выборах.
Объясни, почему данное утверждение является мифом, приведи факты и ссылки на законодательство.
Будь убедительным, но не агрессивным. Используй факты и логику."""
        
        user_prompt = f"""Контекст из базы знаний:
{chr(10).join([doc['content'] for doc in context])}

Миф: {myth}

Объясни, почему это миф, и приведи правильную информацию на основе контекста."""
        
        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt},
                ],
            )
            return response['message']['content']
        except Exception as e:
            logger.error(f"Ошибка при генерации объяснения мифа: {e}")
            return "Извините, не удалось сгенерировать объяснение."
    
    def check_model_availability(self) -> bool:
        """
        Проверить доступность модели
        
        Returns:
            True, если модель доступна, False иначе
        """
        try:
            # Пробуем сделать простой запрос
            response = self.client.chat(
                model=self.model,
                messages=[{'role': 'user', 'content': 'Привет'}],
            )
            return True
        except Exception as e:
            logger.error(f"Модель недоступна: {e}")
            return False



