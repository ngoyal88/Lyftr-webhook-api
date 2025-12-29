import hmac
import hashlib
import json
import pytest
from fastapi.testclient import TestClient
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from main import app
from config import settings

client = TestClient(app)


def compute_signature(body: str, secret: str) -> str:
    """Compute HMAC-SHA256 signature"""
    return hmac.new(
        secret.encode('utf-8'),
        body.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()


def test_webhook_missing_signature():
    """Test webhook with missing signature returns 401"""
    payload = {
        "message_id": "test1",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello"
    }
    
    response = client.post("/webhook", json=payload)
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid signature"


def test_webhook_invalid_signature():
    """Test webhook with invalid signature returns 401"""
    payload = {
        "message_id": "test2",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello"
    }
    
    response = client.post(
        "/webhook",
        json=payload,
        headers={"X-Signature": "invalid_signature"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid signature"


def test_webhook_valid_signature():
    """Test webhook with valid signature inserts message"""
    payload = {
        "message_id": "test3",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello World"
    }
    
    body = json.dumps(payload)
    signature = compute_signature(body, settings.WEBHOOK_SECRET or "testsecret")
    
    response = client.post(
        "/webhook",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_webhook_duplicate_message():
    """Test webhook with duplicate message_id returns 200 (idempotent)"""
    payload = {
        "message_id": "test_dup",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Duplicate test"
    }
    
    body = json.dumps(payload)
    signature = compute_signature(body, settings.WEBHOOK_SECRET or "testsecret")
    
    # First request
    response1 = client.post(
        "/webhook",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    assert response1.status_code == 200
    
    # Second request with same message_id
    response2 = client.post(
        "/webhook",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    assert response2.status_code == 200
    assert response2.json() == {"status": "ok"}


def test_webhook_invalid_phone_format():
    """Test webhook with invalid phone format returns 422"""
    payload = {
        "message_id": "test_invalid",
        "from": "919876543210",  # Missing +
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Test"
    }
    
    body = json.dumps(payload)
    signature = compute_signature(body, settings.WEBHOOK_SECRET or "testsecret")
    
    response = client.post(
        "/webhook",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    
    assert response.status_code == 422


def test_webhook_invalid_timestamp():
    """Test webhook with invalid timestamp returns 422"""
    payload = {
        "message_id": "test_invalid_ts",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00",  # Missing Z
        "text": "Test"
    }
    
    body = json.dumps(payload)
    signature = compute_signature(body, settings.WEBHOOK_SECRET or "testsecret")
    
    response = client.post(
        "/webhook",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    
    assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])