"""
Векторная база знаний для RAG
"""
import os
import logging
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings as ChromaSettings
from chromadb.utils import embedding_functions
from sentence_transformers import SentenceTransformer

from config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    """Класс для работы с векторной базой знаний"""
    
    def __init__(self, force_recreate: bool = False):
        """
        Инициализация векторного хранилища
        
        Args:
            force_recreate: Если True, пересоздать коллекцию принудительно
        """
        self.client = chromadb.PersistentClient(
            path=settings.chroma_db_path,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        
        # Загружаем модель для эмбеддингов
        logger.info(f"Загружаем модель эмбеддингов: {settings.embeddings_model}")
        self.embeddings_model = SentenceTransformer(settings.embeddings_model)
        
        # Создаем embedding function для ChromaDB
        self.sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=settings.embeddings_model
        )
        
        # Пытаемся получить существующую коллекцию или создать новую
        try:
            if force_recreate:
                # Удаляем старую коллекцию если она есть
                try:
                    self.client.delete_collection(name="knowledge_base")
                    logger.info("Старая коллекция удалена")
                except:
                    pass
                
                # Создаем новую коллекцию
                self.collection = self.client.create_collection(
                    name="knowledge_base",
                    embedding_function=self.sentence_transformer_ef,
                    metadata={"description": "База знаний о выборах и референдумах"}
                )
                logger.info("Создана новая коллекция с правильной embedding function")
            else:
                # Пытаемся получить существующую
                self.collection = self.client.get_collection(
                    name="knowledge_base",
                    embedding_function=self.sentence_transformer_ef
                )
                logger.info("Использована существующая коллекция")
        except Exception as e:
            logger.warning(f"Не удалось получить коллекцию, создаем новую: {e}")
            try:
                self.client.delete_collection(name="knowledge_base")
            except:
                pass
            
            self.collection = self.client.create_collection(
                name="knowledge_base",
                embedding_function=self.sentence_transformer_ef,
                metadata={"description": "База знаний о выборах и референдумах"}
            )
            logger.info("Создана новая коллекция")
        
        logger.info("Векторное хранилище инициализировано")
    
    def load_documents_from_directory(self, directory: str) -> None:
        """
        Загрузить документы из директории в векторное хранилище
        
        Args:
            directory: Путь к директории с документами
        """
        if not os.path.exists(directory):
            logger.warning(f"Директория не найдена: {directory}")
            return
        
        documents = []
        metadatas = []
        ids = []
        
        doc_id = 0
        
        for filename in os.listdir(directory):
            if not filename.endswith('.txt'):
                continue
            
            filepath = os.path.join(directory, filename)
            
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Разбиваем документ на чанки
                chunks = self._split_text(content)
                
                for i, chunk in enumerate(chunks):
                    documents.append(chunk)
                    metadatas.append({
                        "source": filename,
                        "chunk_id": i,
                    })
                    ids.append(f"doc_{doc_id}")
                    doc_id += 1
                
                logger.info(f"Загружен документ: {filename} ({len(chunks)} чанков)")
            
            except Exception as e:
                logger.error(f"Ошибка при загрузке документа {filename}: {e}")
        
        if documents:
            # Добавляем документы в коллекцию
            self.collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids,
            )
            logger.info(f"Загружено {len(documents)} чанков в векторную базу")
    
    def _split_text(self, text: str, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
        """
        Разбить текст на чанки с перекрытием
        
        Args:
            text: Исходный текст
            chunk_size: Размер чанка в символах (увеличен для лучшего контекста)
            overlap: Размер перекрытия между чанками
            
        Returns:
            Список чанков
        """
        # Сначала пробуем разбить по разделам (двойные переводы строк)
        sections = text.split('\n\n')
        
        chunks = []
        current_chunk = ""
        
        for section in sections:
            section = section.strip()
            if not section:
                continue
            
            # Если секция сама по себе большая, разбиваем её
            if len(section) > chunk_size:
                # Сохраняем текущий чанк если он есть
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = ""
                
                # Разбиваем большую секцию по предложениям
                sentences = section.replace('. ', '.|').replace('.\n', '.|').split('|')
                temp_chunk = ""
                
                for sentence in sentences:
                    if len(temp_chunk) + len(sentence) < chunk_size:
                        temp_chunk += sentence
                    else:
                        if temp_chunk:
                            chunks.append(temp_chunk.strip())
                        temp_chunk = sentence
                
                if temp_chunk:
                    current_chunk = temp_chunk
            
            # Если добавление секции не превысит лимит, добавляем
            elif len(current_chunk) + len(section) + 2 < chunk_size:
                if current_chunk:
                    current_chunk += "\n\n" + section
                else:
                    current_chunk = section
            
            # Если превысит, сохраняем текущий и начинаем новый
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = section
        
        # Добавляем последний чанк
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return [c for c in chunks if len(c) > 100]  # Фильтруем слишком короткие чанки
    
    def search(self, query: str, n_results: int = 3) -> List[Dict[str, Any]]:
        """
        Поиск релевантных документов
        
        Args:
            query: Поисковый запрос
            n_results: Количество результатов
            
        Returns:
            Список релевантных документов с метаданными
        """
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
            )
            
            # Форматируем результаты
            formatted_results = []
            
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    formatted_results.append({
                        'content': doc,
                        'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                        'distance': results['distances'][0][i] if results['distances'] else 0,
                    })
            
            return formatted_results
        
        except Exception as e:
            logger.error(f"Ошибка при поиске: {e}")
            return []
    
    def add_document(self, content: str, metadata: Dict[str, Any]) -> None:
        """
        Добавить документ в базу знаний
        
        Args:
            content: Содержимое документа
            metadata: Метаданные документа
        """
        try:
            # Генерируем уникальный ID
            doc_id = f"manual_{metadata.get('source', 'unknown')}_{hash(content)}"
            
            self.collection.add(
                documents=[content],
                metadatas=[metadata],
                ids=[doc_id],
            )
            
            logger.info(f"Добавлен документ: {metadata.get('source', 'unknown')}")
        
        except Exception as e:
            logger.error(f"Ошибка при добавлении документа: {e}")
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Получить статистику коллекции"""
        try:
            count = self.collection.count()
            return {
                "total_documents": count,
                "collection_name": self.collection.name,
            }
        except Exception as e:
            logger.error(f"Ошибка при получении статистики: {e}")
            return {}
    
    def reset_collection(self) -> None:
        """Очистить и пересоздать коллекцию"""
        try:
            logger.info("Удаление старой коллекции...")
            self.client.delete_collection(name="knowledge_base")
            
            logger.info("Создание новой коллекции...")
            self.collection = self.client.create_collection(
                name="knowledge_base",
                embedding_function=self.sentence_transformer_ef,
                metadata={"description": "База знаний о выборах и референдумах"}
            )
            
            logger.info("✅ Коллекция успешно пересоздана")
        except Exception as e:
            logger.error(f"Ошибка при сбросе коллекции: {e}")
            raise



