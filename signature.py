import hmac
import hashlib
from config import settings


def compute_signature(body: bytes) -> str:
    """Compute HMAC-SHA256 signature of request body"""
    secret = settings.WEBHOOK_SECRET.encode('utf-8')
    signature = hmac.new(secret, body, hashlib.sha256)
    return signature.hexdigest()


def verify_signature(body: bytes, provided_signature: str) -> bool:
    """Verify HMAC signature matches the computed signature"""
    if not provided_signature:
        return False
    
    expected_signature = compute_signature(body)
    return hmac.compare_digest(expected_signature, provided_signature)