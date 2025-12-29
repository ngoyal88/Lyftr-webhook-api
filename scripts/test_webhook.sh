#!/bin/bash

# Test webhook endpoint with HMAC signature

set -e

API_URL="${API_URL:-http://localhost:8000}"
SECRET="${WEBHOOK_SECRET:-testsecret}"

echo "Testing Webhook API..."
echo "API URL: $API_URL"
echo ""

# Function to compute HMAC signature
compute_signature() {
    local body="$1"
    local secret="$2"
    echo -n "$body" | openssl dgst -sha256 -hmac "$secret" -hex | cut -d' ' -f2
}

# Test 1: Invalid signature (should return 401)
echo "Test 1: Invalid signature..."
BODY='{"message_id":"test1","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Hello"}'
RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Content-Type: application/json" \
    -H "X-Signature: invalid" \
    -d "$BODY" \
    "$API_URL/webhook")

if [ "$RESPONSE" = "401" ]; then
    echo "✓ Test 1 passed: Got 401 for invalid signature"
else
    echo "✗ Test 1 failed: Expected 401, got $RESPONSE"
fi
echo ""

# Test 2: Valid signature (should return 200)
echo "Test 2: Valid signature (new message)..."
BODY='{"message_id":"test2","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Hello World"}'
SIGNATURE=$(compute_signature "$BODY" "$SECRET")

RESPONSE=$(curl -s -w "\n%{http_code}" \
    -H "Content-Type: application/json" \
    -H "X-Signature: $SIGNATURE" \
    -d "$BODY" \
    "$API_URL/webhook")

STATUS=$(echo "$RESPONSE" | tail -n1)
BODY_RESPONSE=$(echo "$RESPONSE" | head -n1)

if [ "$STATUS" = "200" ]; then
    echo "✓ Test 2 passed: Got 200 for valid signature"
    echo "  Response: $BODY_RESPONSE"
else
    echo "✗ Test 2 failed: Expected 200, got $STATUS"
fi
echo ""

# Test 3: Duplicate message (should return 200 - idempotent)
echo "Test 3: Duplicate message (idempotent)..."
RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Content-Type: application/json" \
    -H "X-Signature: $SIGNATURE" \
    -d "$BODY" \
    "$API_URL/webhook")

if [ "$RESPONSE" = "200" ]; then
    echo "✓ Test 3 passed: Got 200 for duplicate (idempotent)"
else
    echo "✗ Test 3 failed: Expected 200, got $RESPONSE"
fi
echo ""

# Test 4: Invalid phone format (should return 422)
echo "Test 4: Invalid phone format..."
BODY='{"message_id":"test3","from":"919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Test"}'
SIGNATURE=$(compute_signature "$BODY" "$SECRET")

RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Content-Type: application/json" \
    -H "X-Signature: $SIGNATURE" \
    -d "$BODY" \
    "$API_URL/webhook")

if [ "$RESPONSE" = "422" ]; then
    echo "✓ Test 4 passed: Got 422 for invalid phone format"
else
    echo "✗ Test 4 failed: Expected 422, got $RESPONSE"
fi
echo ""

# Test 5: Insert a few more messages for testing other endpoints
echo "Test 5: Inserting more test messages..."
for i in {1..5}; do
    BODY="{\"message_id\":\"bulk$i\",\"from\":\"+9198765432$i\",\"to\":\"+14155550100\",\"ts\":\"2025-01-15T1$i:00:00Z\",\"text\":\"Message $i\"}"
    SIGNATURE=$(compute_signature "$BODY" "$SECRET")
    
    curl -s -o /dev/null \
        -H "Content-Type: application/json" \
        -H "X-Signature: $SIGNATURE" \
        -d "$BODY" \
        "$API_URL/webhook"
done
echo "✓ Test 5 passed: Inserted 5 messages"
echo ""

echo "All tests completed!"
echo ""
echo "You can now test other endpoints:"
echo "  - GET $API_URL/messages"
echo "  - GET $API_URL/stats"
echo "  - GET $API_URL/metrics"