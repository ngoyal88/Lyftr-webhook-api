import logging
import json
import sys
from datetime import datetime
from config import settings


class JSONFormatter(logging.Formatter):
    """Format logs as JSON"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "message": record.getMessage(),
        }
        
        # Add extra fields
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        if hasattr(record, "method"):
            log_data["method"] = record.method
        if hasattr(record, "path"):
            log_data["path"] = record.path
        if hasattr(record, "status"):
            log_data["status"] = record.status
        if hasattr(record, "latency_ms"):
            log_data["latency_ms"] = record.latency_ms
        if hasattr(record, "message_id"):
            log_data["message_id"] = record.message_id
        if hasattr(record, "dup"):
            log_data["dup"] = record.dup
        if hasattr(record, "result"):
            log_data["result"] = record.result
        if hasattr(record, "event"):
            log_data["event"] = record.event
        
        return json.dumps(log_data)


def setup_logger() -> logging.Logger:
    """Setup structured JSON logger"""
    logger = logging.getLogger("webhook_api")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL, logging.INFO))
    
    # Remove existing handlers
    logger.handlers = []
    
    # Console handler with JSON formatter
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)
    
    return logger


def log_request(
    logger: logging.Logger,
    request_id: str,
    method: str,
    path: str,
    status: int,
    latency_ms: float,
    **kwargs
):
    """Log HTTP request with structured data"""
    extra = {
        "request_id": request_id,
        "method": method,
        "path": path,
        "status": status,
        "latency_ms": latency_ms,
    }
    extra.update(kwargs)
    
    logger.info("Request completed", extra=extra)