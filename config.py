"""
Конфигурация приложения
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Настройки приложения"""
    
    # Telegram
    bot_token: str = Field(..., alias="BOT_TOKEN")
    
    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./chatbot.db",
        alias="DATABASE_URL"
    )
    
    # Ollama
    ollama_host: str = Field(
        default="http://localhost:11434",
        alias="OLLAMA_HOST"
    )
    ollama_model: str = Field(
        default="llama3.2:1b",
        alias="OLLAMA_MODEL"
    )
    
    # Embeddings
    embeddings_model: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        alias="EMBEDDINGS_MODEL"
    )
    
    # ChromaDB
    chroma_db_path: str = Field(
        default="./chroma_db",
        alias="CHROMA_DB_PATH"
    )
    
    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    
    # Elections scraper
    elections_months_ahead: int = Field(
        default=3,
        alias="ELECTIONS_MONTHS_AHEAD",
        description="Количество месяцев вперед для парсинга выборов (3, 6, 12)"
    )
    elections_update_interval_hours: int = Field(
        default=24,
        alias="ELECTIONS_UPDATE_INTERVAL_HOURS",
        description="Интервал обновления данных о выборах в часах"
    )
    elections_use_selenium: bool = Field(
        default=True,
        alias="ELECTIONS_USE_SELENIUM",
        description="Использовать Selenium для рендеринга JavaScript"
    )
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


# Создаем глобальный экземпляр настроек
settings = Settings()




