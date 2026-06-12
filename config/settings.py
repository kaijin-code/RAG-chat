from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DASHSCOPE_API_KEY: str = ""
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    EMBEDDING_MODEL: str = "text-embedding-v3"
    LLM_MODEL: str = "qwen-plus"
    LLM_TEMPERATURE: float = 0.3

    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 64
    MIN_CHUNK_SIZE: int = 50

    TOP_K: int = 5
    RERANK_TOP_N: int = 3
    ENABLE_QUERY_REWRITE: bool = True

    CHROMA_PERSIST_DIR: str = "./chroma_data"
    CHROMA_COLLECTION: str = "documents"
    DOCUMENT_DIR: str = "./data"

    REDIS_URL: str = "redis://localhost:6379/6"
    REDIS_PASSWORD: str = "123456"
    ENABLE_MEMORY: bool = True
    MAX_HISTORY_TURNS: int = 5
    ENABLE_LONG_TERM_MEMORY: bool = True
    SUMMARY_MAX_TOKENS: int = 500

    JWT_SECRET_KEY: str = "change-me-in-production-use-a-random-64-char-string"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    AUTH_DB_PATH: str = "./data/auth.db"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
