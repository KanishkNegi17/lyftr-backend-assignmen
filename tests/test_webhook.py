import requests
import hmac
import hashlib
import json
import uuid
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000"
SECRET = "mysecretkey123"

def generate_signature(payload_str: str, secret: str) -> str:
    return hmac.new(key=secret.encode(), msg=payload_str.encode(), digestmod=hashlib.sha256).hexdigest()

def test_webhook():
    print("--- RUNNING WEBHOOK TESTS ---")

    # 1. Security Check
    print("1. Testing Missing Signature...", end=" ")
    r = requests.post(f"{BASE_URL}/webhook", json={})
    print("PASSED" if r.status_code == 401 else f"FAILED {r.status_code}")

    # 2. Valid Insert
    print("2. Testing Valid Insert...", end=" ")
    msg_id = str(uuid.uuid4())
    payload = {
        "message_id": msg_id,
        "from": "+919876543210",
        "to": "+2222222222",
        "text": "Webhook Test",
        "ts": "2025-01-01T10:00:00Z"
    }
    payload_str = json.dumps(payload)
    sig = generate_signature(payload_str, SECRET)
    r = requests.post(f"{BASE_URL}/webhook", data=payload_str, headers={"X-Signature": sig})
    print("PASSED" if r.status_code == 200 else f"FAILED {r.status_code}")

    # 3. Duplicate Check
    print("3. Testing Duplicate Handling...", end=" ")
    # Send exact same message again
    r = requests.post(f"{BASE_URL}/webhook", data=payload_str, headers={"X-Signature": sig})
    print("PASSED" if r.status_code == 200 else f"FAILED {r.status_code}")
    
    print("--------------------------------\n")

# if __name__ == "__main__":
#     test_webhook