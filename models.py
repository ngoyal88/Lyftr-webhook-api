import sqlite3
import os
from pathlib import Path
from config import settings
from logging_utils import setup_logger

logger = setup_logger()


def get_db_connection():
    """Get database connection"""
    db_path = settings.db_path
    
    # Ensure directory exists
    db_dir = os.path.dirname(db_path)
    if db_dir:
        Path(db_dir).mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database schema"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Create messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                message_id TEXT PRIMARY KEY,
                from_msisdn TEXT NOT NULL,
                to_msisdn TEXT NOT NULL,
                ts TEXT NOT NULL,
                text TEXT,
                created_at TEXT NOT NULL
            )
        """)
        
        # Create index for common queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_ts 
            ON messages(ts, message_id)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_from 
            ON messages(from_msisdn)
        """)
        
        conn.commit()
        logger.info("Database schema initialized")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        raise
    finally:
        conn.close()


def check_db_health() -> bool:
    """Check if database is accessible and schema exists"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='messages'")
        result = cursor.fetchone()
        conn.close()
        return result is not None
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False