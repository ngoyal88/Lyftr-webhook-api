import os
from typing import Optional


class Settings:
    """Application settings loaded from environment variables"""
    
    def __init__(self):
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:////data/app.db")
        self.WEBHOOK_SECRET: str = os.getenv("WEBHOOK_SECRET", "")
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
        self.HOST: str = os.getenv("HOST", "0.0.0.0")
        self.PORT: int = int(os.getenv("PORT", "8000"))
    
    @property
    def db_path(self) -> str:
        """Extract database file path from DATABASE_URL"""
        if self.DATABASE_URL.startswith("sqlite:///"):
            return self.DATABASE_URL.replace("sqlite:///", "")
        return "/data/app.db"


settings = Settings()