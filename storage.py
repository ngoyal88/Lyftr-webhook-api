import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Any
from models import get_db_connection
from schemas import WebhookPayload, MessagesResponse, Message, StatsResponse, SenderCount
from logging_utils import setup_logger

logger = setup_logger()


class MessageExists(Exception):
    """Raised when message_id already exists"""
    pass


def insert_message(payload: WebhookPayload) -> bool:
    """
    Insert message into database (idempotent)
    Returns True if message already existed (duplicate), False if newly created
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Check if message already exists
        cursor.execute(
            "SELECT message_id FROM messages WHERE message_id = ?",
            (payload.message_id,)
        )
        existing = cursor.fetchone()
        
        if existing:
            # Message already exists, return True for duplicate
            return True
        
        # Insert new message
        created_at = datetime.utcnow().isoformat() + "Z"
        cursor.execute(
            """
            INSERT INTO messages (message_id, from_msisdn, to_msisdn, ts, text, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.message_id,
                payload.from_,
                payload.to,
                payload.ts,
                payload.text,
                created_at
            )
        )
        conn.commit()
        return False  # New message created
        
    except Exception as e:
        conn.rollback()
        logger.error(f"Error inserting message: {e}")
        raise
    finally:
        conn.close()


def get_messages(
    limit: int = 50,
    offset: int = 0,
    from_filter: Optional[str] = None,
    since: Optional[str] = None,
    q: Optional[str] = None
) -> MessagesResponse:
    """Get paginated and filtered messages"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Build WHERE clause
        where_clauses = []
        params = []
        
        if from_filter:
            where_clauses.append("from_msisdn = ?")
            params.append(from_filter)
        
        if since:
            where_clauses.append("ts >= ?")
            params.append(since)
        
        if q:
            where_clauses.append("text LIKE ?")
            params.append(f"%{q}%")
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        # Get total count
        count_query = f"SELECT COUNT(*) FROM messages WHERE {where_sql}"
        cursor.execute(count_query, params)
        total = cursor.fetchone()[0]
        
        # Get paginated data
        query = f"""
            SELECT message_id, from_msisdn, to_msisdn, ts, text
            FROM messages
            WHERE {where_sql}
            ORDER BY ts ASC, message_id ASC
            LIMIT ? OFFSET ?
        """
        cursor.execute(query, params + [limit, offset])
        rows = cursor.fetchall()
        
        messages = [
            Message(
                message_id=row["message_id"],
                from_=row["from_msisdn"],
                to=row["to_msisdn"],
                ts=row["ts"],
                text=row["text"]
            )
            for row in rows
        ]
        
        return MessagesResponse(
            data=messages,
            total=total,
            limit=limit,
            offset=offset
        )
    
    finally:
        conn.close()


def get_stats() -> StatsResponse:
    """Get message statistics"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Total messages
        cursor.execute("SELECT COUNT(*) FROM messages")
        total_messages = cursor.fetchone()[0]
        
        # Senders count
        cursor.execute("SELECT COUNT(DISTINCT from_msisdn) FROM messages")
        senders_count = cursor.fetchone()[0]
        
        # Messages per sender (top 10)
        cursor.execute("""
            SELECT from_msisdn, COUNT(*) as count
            FROM messages
            GROUP BY from_msisdn
            ORDER BY count DESC
            LIMIT 10
        """)
        messages_per_sender = [
            SenderCount(from_=row["from_msisdn"], count=row["count"])
            for row in cursor.fetchall()
        ]
        
        # First and last message timestamps
        cursor.execute("SELECT MIN(ts) as first, MAX(ts) as last FROM messages")
        row = cursor.fetchone()
        first_message_ts = row["first"]
        last_message_ts = row["last"]
        
        return StatsResponse(
            total_messages=total_messages,
            senders_count=senders_count,
            messages_per_sender=messages_per_sender,
            first_message_ts=first_message_ts,
            last_message_ts=last_message_ts
        )
    
    finally:
        conn.close()