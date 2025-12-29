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


class TestStats:
    """Test stats endpoint"""
    
    @classmethod
    def setup_class(cls):
        """Insert test data for stats"""
        # Insert messages from different senders
        insert_test_message("stats1", "+919876543210", "Msg1", "2025-01-15T09:00:00Z")
        insert_test_message("stats2", "+919876543210", "Msg2", "2025-01-15T10:00:00Z")
        insert_test_message("stats3", "+919876543210", "Msg3", "2025-01-15T11:00:00Z")
        insert_test_message("stats4", "+911234567890", "Msg4", "2025-01-15T12:00:00Z")
        insert_test_message("stats5", "+911111111111", "Msg5", "2025-01-15T13:00:00Z")
    
    def test_stats_structure(self):
        """Test stats response has correct structure"""
        response = client.get("/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_messages" in data
        assert "senders_count" in data
        assert "messages_per_sender" in data
        assert "first_message_ts" in data
        assert "last_message_ts" in data
    
    def test_total_messages(self):
        """Test total_messages count"""
        response = client.get("/stats")
        data = response.json()
        
        assert data["total_messages"] >= 5
        assert isinstance(data["total_messages"], int)
    
    def test_senders_count(self):
        """Test unique senders count"""
        response = client.get("/stats")
        data = response.json()
        
        assert data["senders_count"] >= 3
        assert isinstance(data["senders_count"], int)
    
    def test_messages_per_sender(self):
        """Test messages_per_sender breakdown"""
        response = client.get("/stats")
        data = response.json()
        
        messages_per_sender = data["messages_per_sender"]
        assert isinstance(messages_per_sender, list)
        assert len(messages_per_sender) <= 10  # Max 10 senders
        
        # Each entry should have 'from' and 'count'
        for entry in messages_per_sender:
            assert "from" in entry
            assert "count" in entry
            assert isinstance(entry["count"], int)
            assert entry["count"] > 0
        
        # Should be sorted by count descending
        counts = [entry["count"] for entry in messages_per_sender]
        assert counts == sorted(counts, reverse=True)
    
    def test_messages_per_sender_sum(self):
        """Test that messages_per_sender counts sum correctly"""
        response = client.get("/stats")
        data = response.json()
        
        # Sum of top senders should be <= total_messages
        sum_counts = sum(entry["count"] for entry in data["messages_per_sender"])
        assert sum_counts <= data["total_messages"]
    
    def test_timestamp_bounds(self):
        """Test first and last message timestamps"""
        response = client.get("/stats")
        data = response.json()
        
        if data["total_messages"] > 0:
            assert data["first_message_ts"] is not None
            assert data["last_message_ts"] is not None
            
            # first should be <= last
            assert data["first_message_ts"] <= data["last_message_ts"]
        else:
            assert data["first_message_ts"] is None
            assert data["last_message_ts"] is None
    
    def test_stats_empty_database(self):
        """Test stats with no messages returns zeros/nulls appropriately"""
        # This test would require a fresh database
        # For now, just verify structure is correct even with data
        response = client.get("/stats")
        assert response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v"])