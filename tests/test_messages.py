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


def insert_test_message(message_id: str, from_num: str, text: str, ts: str):
    """Helper to insert a test message"""
    payload = {
        "message_id": message_id,
        "from": from_num,
        "to": "+14155550100",
        "ts": ts,
        "text": text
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
    return response.status_code == 200


class TestMessages:
    """Test messages endpoint"""
    
    @classmethod
    def setup_class(cls):
        """Insert test data"""
        # Insert test messages
        insert_test_message("msg1", "+919876543210", "Hello", "2025-01-15T09:00:00Z")
        insert_test_message("msg2", "+919876543210", "World", "2025-01-15T10:00:00Z")
        insert_test_message("msg3", "+911234567890", "Test", "2025-01-15T11:00:00Z")
        insert_test_message("msg4", "+911234567890", "Message", "2025-01-15T12:00:00Z")
    
    def test_list_all_messages(self):
        """Test listing all messages"""
        response = client.get("/messages")
        assert response.status_code == 200
        
        data = response.json()
        assert "data" in data
        assert "total" in data
        assert "limit" in data
        assert "offset" in data
        assert data["total"] >= 4
    
    def test_pagination_limit(self):
        """Test pagination with limit"""
        response = client.get("/messages?limit=2")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["data"]) <= 2
        assert data["limit"] == 2
    
    def test_pagination_offset(self):
        """Test pagination with offset"""
        response = client.get("/messages?limit=2&offset=2")
        assert response.status_code == 200
        
        data = response.json()
        assert data["offset"] == 2
    
    def test_filter_by_from(self):
        """Test filtering by sender"""
        response = client.get("/messages?from=%2B919876543210")
        assert response.status_code == 200
        
        data = response.json()
        for msg in data["data"]:
            assert msg["from"] == "+919876543210"
    
    def test_filter_by_since(self):
        """Test filtering by timestamp"""
        response = client.get("/messages?since=2025-01-15T10:30:00Z")
        assert response.status_code == 200
        
        data = response.json()
        for msg in data["data"]:
            assert msg["ts"] >= "2025-01-15T10:30:00Z"
    
    def test_filter_by_text_search(self):
        """Test text search"""
        response = client.get("/messages?q=Hello")
        assert response.status_code == 200
        
        data = response.json()
        if len(data["data"]) > 0:
            # At least one message should contain "Hello"
            texts = [msg.get("text", "") for msg in data["data"]]
            assert any("Hello" in text or "hello" in text.lower() for text in texts if text)
    
    def test_ordering(self):
        """Test messages are ordered by ts ASC, message_id ASC"""
        response = client.get("/messages")
        assert response.status_code == 200
        
        data = response.json()
        messages = data["data"]
        
        # Check ordering
        for i in range(len(messages) - 1):
            current = messages[i]
            next_msg = messages[i + 1]
            
            # Should be ordered by ts first
            assert current["ts"] <= next_msg["ts"]
            
            # If same ts, should be ordered by message_id
            if current["ts"] == next_msg["ts"]:
                assert current["message_id"] <= next_msg["message_id"]
    
    def test_invalid_limit(self):
        """Test invalid limit parameter"""
        response = client.get("/messages?limit=0")
        assert response.status_code == 422
        
        response = client.get("/messages?limit=200")
        assert response.status_code == 422
    
    def test_invalid_offset(self):
        """Test invalid offset parameter"""
        response = client.get("/messages?offset=-1")
        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])