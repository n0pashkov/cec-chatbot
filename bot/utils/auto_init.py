"""
Модуль автоматической инициализации всех компонентов при запуске бота
"""
import os
import json
import logging
from typing import Optional

from rag import VectorStore
from database.db import AsyncSessionLocal
from database.models import PollingStation
from sqlalchemy import select

logger = logging.getLogger(__name__)


async def check_and_init_polling_stations() -> bool:
    """
    Проверить наличие избирательных участков в БД и загрузить при необходимости
    
    Returns:
        True если участки были загружены, False если уже существовали
    """
    try:
        async with AsyncSessionLocal() as session:
            # Проверяем наличие участков
            result = await session.execute(select(PollingStation))
            stations = result.scalars().all()
            
            if stations:
                logger.info(f"✅ Избирательные участки уже загружены: {len(stations)} шт.")
                return False
            
            # Загружаем участки из JSON
            json_path = 'data/polling_stations.json'
            if not os.path.exists(json_path):
                logger.warning(f"⚠️  Файл {json_path} не найден. Пропускаем загрузку участков.")
                return False
            
            logger.info("📥 Загружаю избирательные участки из JSON...")
            
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            stations_data = data.get('stations', [])
            
            # Добавляем участки в БД
            for station_data in stations_data:
                station = PollingStation(
                    uik_number=station_data['uik_number'],
                    region=station_data['region'],
                    address=station_data['address'],
                    working_hours=station_data.get('working_hours', '08:00-20:00'),
                    phone=station_data.get('phone'),
                    latitude=station_data.get('latitude'),
                    longitude=station_data.get('longitude')
                )
                session.add(station)
            
            await session.commit()
            logger.info(f"✅ Загружено {len(stations_data)} избирательных участков")
            return True
            
    except Exception as e:
        logger.error(f"❌ Ошибка при загрузке избирательных участков: {e}")
        return False


def check_and_init_vector_store() -> Optional[VectorStore]:
    """
    Проверить наличие векторной базы знаний и создать/проиндексировать при необходимости
    
    Returns:
        VectorStore instance или None при ошибке
    """
    try:
        # Создаем векторное хранилище без принудительного пересоздания
        vector_store = VectorStore(force_recreate=False)
        
        # Проверяем количество документов
        stats = vector_store.get_collection_stats()
        doc_count = stats.get('total_documents', 0)
        
        if doc_count > 0:
            logger.info(f"✅ Векторная база знаний уже проиндексирована: {doc_count} документов")
            return vector_store
        
        # Если документов нет - индексируем
        logger.info("📚 Векторная база пуста. Начинаю индексацию документов...")
        
        kb_path = 'docs/knowledge_base/'
        if not os.path.exists(kb_path):
            logger.warning(f"⚠️  Директория {kb_path} не найдена. Создаю пустую векторную базу.")
            return vector_store
        
        # Загружаем документы
        vector_store.load_documents_from_directory(kb_path)
        
        # Проверяем результат
        stats = vector_store.get_collection_stats()
        doc_count = stats.get('total_documents', 0)
        logger.info(f"✅ Векторная база проиндексирована: {doc_count} документов")
        
        return vector_store
        
    except Exception as e:
        logger.error(f"❌ Ошибка при инициализации векторной базы: {e}")
        logger.warning("⚠️  Бот будет работать без RAG-функциональности")
        return None


async def auto_initialize_all() -> dict:
    """
    Автоматическая инициализация всех компонентов системы
    
    Returns:
        Словарь с результатами инициализации
    """
    logger.info("=" * 80)
    logger.info("🚀 АВТОМАТИЧЕСКАЯ ИНИЦИАЛИЗАЦИЯ КОМПОНЕНТОВ")
    logger.info("=" * 80)
    
    results = {
        'polling_stations_loaded': False,
        'vector_store_initialized': False,
        'vector_store': None,
    }
    
    # 1. Инициализация избирательных участков
    logger.info("\n1️⃣  Проверка избирательных участков...")
    results['polling_stations_loaded'] = await check_and_init_polling_stations()
    
    # 2. Инициализация векторной базы знаний
    logger.info("\n2️⃣  Проверка векторной базы знаний...")
    results['vector_store'] = check_and_init_vector_store()
    results['vector_store_initialized'] = results['vector_store'] is not None
    
    # Итоговая информация
    logger.info("\n" + "=" * 80)
    logger.info("📊 РЕЗУЛЬТАТЫ АВТОИНИЦИАЛИЗАЦИИ:")
    logger.info(f"   • Избирательные участки: {'✅ Загружены' if results['polling_stations_loaded'] else '✅ Уже существуют'}")
    logger.info(f"   • Векторная база знаний: {'✅ Проиндексирована' if results['vector_store_initialized'] else '⚠️  Не инициализирована'}")
    logger.info("=" * 80 + "\n")
    
    return results


def force_reindex_vector_store() -> bool:
    """
    Принудительная переиндексация векторной базы знаний
    (Используется при необходимости обновления данных)
    
    Returns:
        True если переиндексация успешна
    """
    try:
        logger.info("🔄 Принудительная переиндексация векторной базы...")
        
        # Пересоздаем коллекцию
        vector_store = VectorStore(force_recreate=True)
        
        # Загружаем документы
        kb_path = 'docs/knowledge_base/'
        if os.path.exists(kb_path):
            vector_store.load_documents_from_directory(kb_path)
            
            stats = vector_store.get_collection_stats()
            doc_count = stats.get('total_documents', 0)
            logger.info(f"✅ Переиндексация завершена: {doc_count} документов")
            return True
        else:
            logger.error(f"❌ Директория {kb_path} не найдена")
            return False
            
    except Exception as e:
        logger.error(f"❌ Ошибка при переиндексации: {e}")
        return False


async def force_reload_polling_stations() -> bool:
    """
    Принудительная перезагрузка избирательных участков
    (Используется при необходимости обновления данных)
    
    Returns:
        True если перезагрузка успешна
    """
    try:
        logger.info("🔄 Принудительная перезагрузка избирательных участков...")
        
        async with AsyncSessionLocal() as session:
            # Удаляем все существующие участки
            result = await session.execute(select(PollingStation))
            stations = result.scalars().all()
            
            for station in stations:
                await session.delete(station)
            
            await session.commit()
            logger.info(f"🗑️  Удалено {len(stations)} старых участков")
            
            # Загружаем заново
            json_path = 'data/polling_stations.json'
            if not os.path.exists(json_path):
                logger.error(f"❌ Файл {json_path} не найден")
                return False
            
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            stations_data = data.get('stations', [])
            
            for station_data in stations_data:
                station = PollingStation(
                    uik_number=station_data['uik_number'],
                    region=station_data['region'],
                    address=station_data['address'],
                    working_hours=station_data.get('working_hours', '08:00-20:00'),
                    phone=station_data.get('phone'),
                    latitude=station_data.get('latitude'),
                    longitude=station_data.get('longitude')
                )
                session.add(station)
            
            await session.commit()
            logger.info(f"✅ Перезагружено {len(stations_data)} избирательных участков")
            return True
            
    except Exception as e:
        logger.error(f"❌ Ошибка при перезагрузке участков: {e}")
        return False



