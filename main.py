import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse

from config import settings
from logging_utils import setup_logger, log_request
from metrics import metrics_registry, increment_counter, observe_latency
from models import init_db, check_db_health
from storage import (
    insert_message,
    get_messages,
    get_stats,
    MessageExists,
)
from schemas import WebhookPayload, MessagesResponse, StatsResponse
from signature import verify_signature

logger = setup_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("Starting application", extra={"event": "startup"})
    
    # Validate webhook secret
    if not settings.WEBHOOK_SECRET:
        logger.error("WEBHOOK_SECRET not set", extra={"event": "startup_failed"})
        raise ValueError("WEBHOOK_SECRET must be set")
    
    # Initialize database
    try:
        init_db()
        logger.info("Database initialized", extra={"event": "db_init"})
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}", extra={"event": "db_init_failed"})
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down application", extra={"event": "shutdown"})


app = FastAPI(title="Webhook API", lifespan=lifespan)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log all requests and track metrics"""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    request.state.start_time = time.time()
    
    response = await call_next(request)
    
    latency_ms = (time.time() - request.state.start_time) * 1000
    
    # Log request
    log_data = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "level": "INFO",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "latency_ms": round(latency_ms, 2),
    }
    
    # Add webhook-specific fields
    if hasattr(request.state, "webhook_log_data"):
        log_data.update(request.state.webhook_log_data)
    
    logger.info("Request completed", extra=log_data)
    
    # Track metrics
    increment_counter(
        "http_requests_total",
        {"path": request.url.path, "status": str(response.status_code)}
    )
    observe_latency(latency_ms)
    
    return response


@app.post("/webhook")
async def webhook(request: Request):
    """Ingest WhatsApp-like messages with HMAC signature verification"""
    
    # Read raw body for signature verification
    body = await request.body()
    signature = request.headers.get("X-Signature", "")
    
    # Verify signature
    if not verify_signature(body, signature):
        request.state.webhook_log_data = {
            "result": "invalid_signature",
            "dup": False,
        }
        increment_counter("webhook_requests_total", {"result": "invalid_signature"})
        logger.error("Invalid signature", extra={"request_id": request.state.request_id})
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "invalid signature"}
        )
    
    # Parse and validate payload
    try:
        payload = WebhookPayload.model_validate_json(body)
    except Exception as e:
        request.state.webhook_log_data = {
            "result": "validation_error",
            "dup": False,
        }
        increment_counter("webhook_requests_total", {"result": "validation_error"})
        logger.error(f"Validation error: {e}", extra={"request_id": request.state.request_id})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(e)}
        )
    
    # Insert message (idempotent)
    try:
        is_duplicate = insert_message(payload)
        
        result = "duplicate" if is_duplicate else "created"
        request.state.webhook_log_data = {
            "message_id": payload.message_id,
            "result": result,
            "dup": is_duplicate,
        }
        increment_counter("webhook_requests_total", {"result": result})
        
        return {"status": "ok"}
    
    except Exception as e:
        logger.error(f"Error inserting message: {e}", extra={"request_id": request.state.request_id})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"}
        )


@app.get("/messages", response_model=MessagesResponse)
async def list_messages(
    limit: int = 50,
    offset: int = 0,
    from_: Optional[str] = None,
    since: Optional[str] = None,
    q: Optional[str] = None,
):
    """List messages with pagination and filters"""
    
    # Validate parameters
    if limit < 1 or limit > 100:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "limit must be between 1 and 100"}
        )
    
    if offset < 0:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "offset must be >= 0"}
        )
    
    try:
        result = get_messages(
            limit=limit,
            offset=offset,
            from_filter=from_,
            since=since,
            q=q
        )
        return result
    except Exception as e:
        logger.error(f"Error fetching messages: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"}
        )


@app.get("/stats", response_model=StatsResponse)
async def get_statistics():
    """Get message statistics"""
    try:
        return get_stats()
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"}
        )


@app.get("/health/live")
async def health_live():
    """Liveness probe - always returns 200 when app is running"""
    return {"status": "ok"}


@app.get("/health/ready")
async def health_ready():
    """Readiness probe - checks DB and config"""
    
    # Check webhook secret
    if not settings.WEBHOOK_SECRET:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not ready", "reason": "WEBHOOK_SECRET not set"}
        )
    
    # Check database
    if not check_db_health():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not ready", "reason": "database not ready"}
        )
    
    return {"status": "ready"}


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics():
    """Prometheus-style metrics endpoint"""
    return metrics_registry.export()