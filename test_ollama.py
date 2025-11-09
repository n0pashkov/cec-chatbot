#!/usr/bin/env python3
"""
Тестовый скрипт для проверки подключения к Ollama
"""
import sys
import logging
from typing import Optional
import ollama
import requests
from config import settings

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_ollama_connection() -> bool:
    """Проверка доступности Ollama сервера"""
    print("\n" + "="*60)
    print("ТЕСТ 1: Проверка доступности Ollama сервера")
    print("="*60)
    
    host = settings.ollama_host
    print(f"Host из .env: {host}")
    
    # Проверяем указанный хост
    try:
        response = requests.get(f"{host}/api/tags", timeout=5)
        if response.status_code == 200:
            print(f"✅ Ollama сервер доступен на {host}!")
            return True
        else:
            print(f"❌ Ollama сервер вернул статус: {response.status_code}")
    except requests.exceptions.ConnectionError:
        print(f"❌ Не удалось подключиться к {host}")
        
        # Пробуем стандартный порт
        standard_port = "http://localhost:11434"
        if host != standard_port:
            print(f"\nПроверка стандартного порта Ollama: {standard_port}")
            try:
                response = requests.get(f"{standard_port}/api/tags", timeout=5)
                if response.status_code == 200:
                    print(f"✅ Ollama сервер доступен на стандартном порту {standard_port}!")
                    print(f"⚠️  ВАЖНО: В .env указан порт {host}, но сервер работает на {standard_port}")
                    print(f"   Рекомендация: измените OLLAMA_HOST в .env на {standard_port}")
                    return True
            except:
                pass
        
        print(f"\n   Убедитесь, что Ollama сервер запущен:")
        print(f"   - Проверьте: ollama list")
        print(f"   - Или: curl {host}/api/tags")
        print(f"   - Или: curl {standard_port}/api/tags")
        return False
    except requests.exceptions.Timeout:
        print(f"❌ Таймаут при подключении к {host}")
        return False
    except Exception as e:
        print(f"❌ Ошибка при проверке подключения: {e}")
        return False


def test_list_models() -> list:
    """Получение списка доступных моделей"""
    print("\n" + "="*60)
    print("ТЕСТ 2: Список доступных моделей")
    print("="*60)
    
    try:
        # Сначала проверим через прямой HTTP запрос
        host = settings.ollama_host
        print(f"Проверка через HTTP API: {host}/api/tags")
        response = requests.get(f"{host}/api/tags", timeout=10)
        print(f"Статус код: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Сырой ответ API: {data}")
            
            # Проверяем разные форматы ответа
            if 'models' in data:
                model_list = data['models']
            elif isinstance(data, list):
                model_list = data
            else:
                model_list = []
            
            if model_list:
                print(f"✅ Найдено моделей: {len(model_list)}")
                for model in model_list:
                    if isinstance(model, dict):
                        model_name = model.get('name', 'unknown')
                        model_size = model.get('size', 0)
                        size_gb = model_size / (1024**3) if model_size > 0 else 0
                        print(f"   - {model_name} ({size_gb:.2f} GB)")
                    else:
                        print(f"   - {model}")
                return [m.get('name') if isinstance(m, dict) else str(m) for m in model_list]
            else:
                print("⚠️  Список моделей пуст в ответе API")
        
        # Теперь проверим через клиент Ollama
        print("\nПроверка через ollama.Client...")
        client = ollama.Client(host=settings.ollama_host)
        models = client.list()
        
        print(f"Ответ от client.list(): {models}")
        
        if models and 'models' in models:
            model_list = models['models']
            print(f"✅ Найдено моделей через клиент: {len(model_list)}")
            for model in model_list:
                model_name = model.get('name', 'unknown')
                model_size = model.get('size', 0)
                size_gb = model_size / (1024**3) if model_size > 0 else 0
                print(f"   - {model_name} ({size_gb:.2f} GB)")
            return [m.get('name') for m in model_list]
        else:
            print("❌ Не удалось получить список моделей через клиент")
            return []
    except Exception as e:
        print(f"❌ Ошибка при получении списка моделей: {e}")
        import traceback
        traceback.print_exc()
        return []


def test_model_exists(model_name: str, available_models: list) -> bool:
    """Проверка существования модели"""
    print("\n" + "="*60)
    print(f"ТЕСТ 3: Проверка модели '{model_name}'")
    print("="*60)
    
    if not available_models:
        print("❌ Список моделей пуст, пропускаем проверку")
        print(f"\n   Попробуйте загрузить модель:")
        print(f"   ollama pull {model_name}")
        # Проверяем варианты имени модели
        if "llama3.1" in model_name.lower():
            print(f"   Или попробуйте:")
            print(f"   ollama pull llama3.1:8b")
            print(f"   ollama pull llama3.1")
        return False
    
    # Проверяем точное совпадение
    if model_name in available_models:
        print(f"✅ Модель '{model_name}' найдена!")
        return True
    
    # Проверяем частичное совпадение (для случаев типа llama3.1:8b vs llama3.1)
    matching = [m for m in available_models if model_name in m or m in model_name]
    if matching:
        print(f"⚠️  Точное совпадение не найдено, но найдены похожие:")
        for m in matching:
            print(f"   - {m}")
        print(f"\n   Рекомендация: измените OLLAMA_MODEL в .env на одну из этих моделей")
        return False
    
    # Проверяем варианты имени (например, llama3.1 может быть llama3.1:8b)
    base_name = model_name.split(':')[0] if ':' in model_name else model_name
    variants = [m for m in available_models if base_name in m or m.startswith(base_name)]
    if variants:
        print(f"⚠️  Модель '{model_name}' не найдена, но найдены варианты:")
        for v in variants:
            print(f"   - {v}")
        print(f"\n   Рекомендация: измените OLLAMA_MODEL в .env на одну из этих моделей")
        return False
    
    print(f"❌ Модель '{model_name}' не найдена!")
    print(f"\n   Доступные модели:")
    for m in available_models:
        print(f"   - {m}")
    print(f"\n   Рекомендация: загрузите модель командой:")
    print(f"   ollama pull {model_name}")
    # Предлагаем варианты
    if "llama3.1" in model_name.lower() or "3.1" in model_name:
        print(f"\n   Или попробуйте загрузить конкретную версию:")
        print(f"   ollama pull llama3.1:8b")
        print(f"   ollama pull llama3.1:1b")
    return False


def test_model_generation(model_name: str) -> bool:
    """Проверка генерации ответа моделью"""
    print("\n" + "="*60)
    print(f"ТЕСТ 4: Проверка генерации ответа моделью '{model_name}'")
    print("="*60)
    
    try:
        client = ollama.Client(host=settings.ollama_host)
        
        print("Отправка тестового запроса...")
        response = client.chat(
            model=model_name,
            messages=[
                {'role': 'user', 'content': 'Привет! Ответь одним словом: работает?'}
            ],
        )
        
        if response and 'message' in response:
            answer = response['message'].get('content', '')
            print(f"✅ Модель успешно сгенерировала ответ!")
            print(f"   Ответ: {answer[:100]}")
            return True
        else:
            print(f"❌ Модель вернула неожиданный ответ:")
            print(f"   {response}")
            return False
            
    except ollama.ResponseError as e:
        print(f"❌ Ошибка ответа от Ollama: {e}")
        if "model" in str(e).lower() and "not found" in str(e).lower():
            print(f"   Модель '{model_name}' не найдена на сервере")
            print(f"   Попробуйте: ollama pull {model_name}")
        return False
    except Exception as e:
        print(f"❌ Ошибка при генерации ответа: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_llm_client() -> bool:
    """Проверка работы LLMClient из проекта"""
    print("\n" + "="*60)
    print("ТЕСТ 5: Проверка LLMClient из проекта")
    print("="*60)
    
    try:
        from rag.llm_client import LLMClient
        
        print("Инициализация LLMClient...")
        llm_client = LLMClient()
        
        print(f"Модель: {llm_client.model}")
        print(f"Host: {settings.ollama_host}")
        
        print("Проверка доступности модели через LLMClient...")
        is_available = llm_client.check_model_availability()
        
        if is_available:
            print("✅ LLMClient успешно подключился к модели!")
            
            # Пробуем сгенерировать ответ с пустым контекстом
            print("Тестовая генерация ответа...")
            answer = llm_client.generate_answer(
                question="Привет! Как дела?",
                context=[],
                system_prompt="Ты помощник. Отвечай кратко."
            )
            print(f"✅ Ответ сгенерирован: {answer[:100]}...")
            return True
        else:
            print("❌ LLMClient не может подключиться к модели")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка при тестировании LLMClient: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Основная функция тестирования"""
    print("\n" + "="*60)
    print("ТЕСТИРОВАНИЕ ПОДКЛЮЧЕНИЯ К OLLAMA")
    print("="*60)
    print(f"\nКонфигурация из .env:")
    print(f"  OLLAMA_HOST: {settings.ollama_host}")
    print(f"  OLLAMA_MODEL: {settings.ollama_model}")
    
    results = []
    
    # Тест 1: Подключение к серверу
    if not test_ollama_connection():
        print("\n❌ ОСТАНОВКА: Ollama сервер недоступен!")
        print("\nРекомендации:")
        print("1. Проверьте, запущен ли Ollama: ollama list")
        print("2. Проверьте правильность порта в .env (обычно 11434)")
        print("3. Если Ollama работает на другом порту, обновите OLLAMA_HOST в .env")
        sys.exit(1)
    results.append(True)
    
    # Тест 2: Список моделей
    available_models = test_list_models()
    if not available_models:
        print("\n⚠️  ВНИМАНИЕ: Не найдено ни одной модели!")
        print("   Загрузите модель командой: ollama pull <model_name>")
        sys.exit(1)
    results.append(True)
    
    # Тест 3: Проверка модели из конфига
    model_name = settings.ollama_model
    model_exists = test_model_exists(model_name, available_models)
    results.append(model_exists)
    
    # Тест 4: Генерация ответа
    if model_exists:
        generation_ok = test_model_generation(model_name)
        results.append(generation_ok)
    else:
        # Попробуем с первой доступной моделью
        print(f"\n⚠️  Пробуем протестировать с первой доступной моделью: {available_models[0]}")
        generation_ok = test_model_generation(available_models[0])
        results.append(generation_ok)
    
    # Тест 5: LLMClient
    llm_ok = test_llm_client()
    results.append(llm_ok)
    
    # Итоги
    print("\n" + "="*60)
    print("ИТОГИ ТЕСТИРОВАНИЯ")
    print("="*60)
    print(f"Подключение к серверу: {'✅' if results[0] else '❌'}")
    print(f"Список моделей: {'✅' if results[1] else '❌'}")
    print(f"Модель найдена: {'✅' if results[2] else '❌'}")
    print(f"Генерация ответа: {'✅' if results[3] else '❌'}")
    print(f"LLMClient работает: {'✅' if results[4] else '❌'}")
    
    if all(results):
        print("\n✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!")
        return 0
    else:
        print("\n❌ НЕКОТОРЫЕ ТЕСТЫ НЕ ПРОЙДЕНЫ")
        print("\nРекомендации:")
        if not results[2]:
            print(f"1. Загрузите модель: ollama pull {model_name}")
            print(f"   Или измените OLLAMA_MODEL в .env на одну из доступных моделей")
        if not results[3]:
            print("2. Проверьте, что модель полностью загружена")
        if not results[4]:
            print("3. Проверьте логи бота на наличие ошибок")
        return 1


if __name__ == "__main__":
    sys.exit(main())

