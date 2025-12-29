# Lyftr Webhook API - Containerized FastAPI Service

A production-ready FastAPI service for ingesting and managing WhatsApp-like messages with HMAC signature verification, pagination, and observability features.

## Features

- ✅ HMAC-SHA256 signature verification for webhook security
- ✅ Idempotent message ingestion (duplicate detection)
- ✅ Paginated message listing with filters
- ✅ Message statistics and analytics
- ✅ Prometheus-style metrics endpoint
- ✅ Structured JSON logging
- ✅ Health check probes (liveness & readiness)
- ✅ SQLite persistence with Docker volumes
- ✅ 12-factor app configuration via environment variables

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Make (optional, but recommended)

### Setup and Run

1. **Clone the repository**
```bash
git clone <repository-url>
cd Lyftr-webhook-api
```

2. **Set environment variables** (optional, defaults provided)
```bash
export WEBHOOK_SECRET="your-secret-key"
export LOG_LEVEL="INFO"
```

3. **Start the service**
```bash
make up
```

The API will be available at `http://localhost:8000`

4. **Check health**
```bash
make health
```

5. **View logs**
```bash
make logs
```

6. **Stop the service**
```bash
make down
```

## Setup Used

- OS: Windows (PowerShell and Git Bash/MINGW64)
- Container runtime: Docker Desktop with Docker Compose v2
- Base image: python:3.11-slim (multi-stage build)
- Networking: Exposes port 8000 on localhost
- Storage: Named volume `db-data` mounting `/data` for SQLite
- Tooling: GNU Make, `curl` for host-side testing
- Defaults: `WEBHOOK_SECRET=testsecret`, `LOG_LEVEL=INFO`, `DATABASE_URL=sqlite:////data/app.db`

## API Endpoints

### 1. POST /webhook

Ingest WhatsApp-like messages with HMAC verification.

**Request:**
```bash
# Compute HMAC signature
BODY='{"message_id":"m1","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Hello"}'
SECRET="testsecret"
SIGNATURE=$(echo -n "$BODY" | openssl dgst -sha256 -hmac "$SECRET" -hex | cut -d' ' -f2)

# Send request
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -H "X-Signature: $SIGNATURE" \
  -d "$BODY"
```

**Response:**
```json
{"status": "ok"}
```

**Error Cases:**
- `401` - Invalid or missing signature
- `422` - Validation error (invalid payload format)

### 2. GET /messages

List messages with pagination and filters.

**Query Parameters:**
- `limit` (optional): Results per page (1-100, default: 50)
- `offset` (optional): Offset for pagination (default: 0)
- `from` (optional): Filter by sender phone number
- `since` (optional): Filter by timestamp (ISO-8601)
- `q` (optional): Free-text search in message text

**Examples:**
```bash
# Basic list
curl "http://localhost:8000/messages"

# Pagination
curl "http://localhost:8000/messages?limit=10&offset=20"

# Filter by sender
curl "http://localhost:8000/messages?from=%2B919876543210"

# Filter by timestamp
curl "http://localhost:8000/messages?since=2025-01-15T09:00:00Z"

# Text search
curl "http://localhost:8000/messages?q=hello"
```

**Response:**
```json
{
  "data": [
    {
      "message_id": "m1",
      "from": "+919876543210",
      "to": "+14155550100",
      "ts": "2025-01-15T10:00:00Z",
      "text": "Hello"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### 3. GET /stats

Get message statistics.

**Example:**
```bash
curl "http://localhost:8000/stats"
```

**Response:**
```json
{
  "total_messages": 123,
  "senders_count": 10,
  "messages_per_sender": [
    {"from": "+919876543210", "count": 50},
    {"from": "+911234567890", "count": 30}
  ],
  "first_message_ts": "2025-01-10T09:00:00Z",
  "last_message_ts": "2025-01-15T10:00:00Z"
}
```

### 4. GET /health/live

Liveness probe - returns 200 when app is running.

```bash
curl http://localhost:8000/health/live
```

### 5. GET /health/ready

Readiness probe - returns 200 when database is ready and config is valid.

```bash
curl http://localhost:8000/health/ready
```

### 6. GET /metrics

Prometheus-style metrics endpoint.

```bash
curl http://localhost:8000/metrics
```

**Metrics Provided:**
- `http_requests_total` - Total HTTP requests by path and status
- `webhook_requests_total` - Webhook outcomes (created, duplicate, invalid_signature, validation_error)
- `request_latency_ms_bucket` - Request latency histogram

## Design Decisions

### 1. HMAC Signature Verification

- **Implementation:** Uses Python's `hmac` library with SHA256 algorithm
- **Security:** Compares signatures using `hmac.compare_digest()` to prevent timing attacks
- **Process:**
  1. Read raw request body bytes
  2. Compute HMAC-SHA256 using `WEBHOOK_SECRET`
  3. Compare hex digest with `X-Signature` header
  4. Reject request with 401 if signatures don't match

### 2. Idempotency Strategy

- **Database Level:** `message_id` is the PRIMARY KEY, ensuring uniqueness
- **Application Level:** 
  1. Check if `message_id` exists before insert
  2. If exists, return 200 without error (idempotent behavior)
  3. If new, insert and return 200
- **Benefits:** 
  - Safe retries without data duplication
  - Graceful handling of network issues
  - No exceptions for duplicate requests

### 3. Pagination Contract

- **Ordering:** Deterministic ordering by `(ts ASC, message_id ASC)`
  - Ensures consistent results across pages
  - Newest messages appear last
- **Total Count:** Always returns total matching records (ignoring limit/offset)
  - Enables proper UI pagination
  - Allows clients to calculate total pages
- **Defaults:** 
  - `limit=50` (max 100)
  - `offset=0`
- **Filters:** All filters can be combined

### 4. Metrics Definition

**Counter Metrics:**
- `http_requests_total{path, status}` - Tracks all HTTP traffic
- `webhook_requests_total{result}` - Tracks webhook outcomes
  - `result="created"` - New message inserted
  - `result="duplicate"` - Message already exists
  - `result="invalid_signature"` - HMAC verification failed
  - `result="validation_error"` - Payload validation failed

**Histogram Metrics:**
- `request_latency_ms` - Request latency with buckets [100, 250, 500, 1000, 2500, 5000]

### 5. Structured Logging

- **Format:** One JSON object per line
- **Required Fields:** ts, level, request_id, method, path, status, latency_ms
- **Webhook Fields:** message_id, dup, result
- **Benefits:**
  - Easy parsing with `jq` or log aggregators
  - Structured querying in log management systems
  - Correlation via request_id

## Project Structure

```
.
├── app/
│   ├── main.py              # FastAPI application & routes
│   ├── config.py            # Environment configuration
│   ├── schemas.py           # Pydantic models
│   ├── signature.py         # HMAC verification
│   ├── models.py            # Database schema
│   ├── storage.py           # Database operations
│   ├── logging_utils.py     # JSON logging
│   └── metrics.py           # Prometheus metrics
├── tests/
│   ├── test_webhook.py      # Webhook tests
│   ├── test_messages.py     # Messages endpoint tests
│   └── test_stats.py        # Stats endpoint tests
├── Dockerfile               # Multi-stage container build
├── docker-compose.yml       # Service orchestration
├── Makefile                 # Build automation
├── requirements.txt         # Python dependencies
└── README.md               # This file
```

## Configuration

All configuration is via environment variables:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `WEBHOOK_SECRET` | Yes | - | HMAC secret for signature verification |
| `DATABASE_URL` | No | `sqlite:////data/app.db` | SQLite database path |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `HOST` | No | `0.0.0.0` | Server host |
| `PORT` | No | `8000` | Server port |

## Testing

Run the test suite:

```bash
make test
```

Manual testing with example scripts:

```bash
# Test webhook with valid signature
./scripts/test_webhook.sh

# Test all endpoints
./scripts/test_all.sh
```

## Development

### Running Locally (without Docker)

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export WEBHOOK_SECRET="testsecret"
export DATABASE_URL="sqlite:///./app.db"

# Run the application
cd app
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Viewing Logs

```bash
# Follow logs
make logs

# View JSON logs with jq
docker compose logs api | grep -o '{.*}' | jq .

# Filter webhook requests
docker compose logs api | grep webhook | jq .
```

## Production Considerations

1. **Security:**
   - Use strong `WEBHOOK_SECRET` (32+ random characters)
   - Rotate secrets periodically
   - Use HTTPS in production
   - Consider rate limiting for webhook endpoint

2. **Performance:**
   - SQLite is suitable for moderate traffic
   - For high traffic, consider PostgreSQL
   - Add connection pooling for production databases
   - Monitor metrics for performance insights

3. **Observability:**
   - Ship logs to centralized logging system
   - Export metrics to Prometheus
   - Set up alerting on error rates
   - Monitor disk usage for SQLite database

4. **Reliability:**
   - Use proper orchestration (Kubernetes/ECS)
   - Configure auto-scaling based on metrics
   - Set up database backups
   - Implement circuit breakers for external dependencies

## Troubleshooting

### Service won't start

1. Check if WEBHOOK_SECRET is set:
```bash
docker compose logs api | grep WEBHOOK_SECRET
```

2. Check database initialization:
```bash
docker compose logs api | grep "Database initialized"
```

### Signature verification fails

1. Ensure body is sent as raw bytes (no extra whitespace)
2. Use correct HMAC-SHA256 algorithm
3. Verify SECRET matches on both sides
4. Check that body encoding is UTF-8

### Database locked errors

SQLite has limited write concurrency. For high traffic:
1. Reduce write frequency
2. Use connection pooling
3. Consider PostgreSQL for production