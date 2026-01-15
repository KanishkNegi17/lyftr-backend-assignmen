import requests
import json
import uuid
import hmac
import hashlib
import time

# --- CONFIGURATION ---
BASE_URL = "http://127.0.0.1:8000"
SECRET = "mysecretkey123"

def insert_msg(sender, text, ts):
    """Helper to insert a message via webhook."""
    payload = {
        "message_id": str(uuid.uuid4()),
        "from": sender,
        "to": "+1234567890",
        "text": text,
        "ts": ts
    }
    payload_str = json.dumps(payload)
    sig = hmac.new(SECRET.encode(), payload_str.encode(), hashlib.sha256).hexdigest()
    requests.post(f"{BASE_URL}/webhook", data=payload_str, headers={"X-Signature": sig})

def test_messages():
    print("--- RUNNING MESSAGES ENDPOINT TESTS ---")

    # 1. SETUP: Seed distinct data to test filters
    print("1. Seeding test data...", end=" ")
    sender_a = "+1110001111"
    sender_b = "+2220002222"
    
    # Insert 3 messages: 2 from Sender A, 1 from Sender B
    insert_msg(sender_a, "Message A1", "2025-01-01T10:00:00Z")
    insert_msg(sender_b, "Message B1", "2025-01-01T11:00:00Z")
    insert_msg(sender_a, "Message A2", "2025-01-01T12:00:00Z")
    
    time.sleep(1) # Wait for DB
    print("DONE")

    # --- TEST 2: Pagination ---
    print("2. Testing Pagination (Limit=1)...", end=" ")
    r = requests.get(f"{BASE_URL}/messages?limit=1")
    data = r.json()
    
    if len(data['data']) == 1 and data['total'] >= 3:
        print(f"PASSED (Got 1 item, Total is {data['total']})")
    else:
        print(f"FAILED (Expected 1 item, got {len(data['data'])})")

    # --- TEST 3: Sender Filter (Crucial 'Plus Sign' Check) ---
    print(f"3. Testing Filter from={sender_a}...", end=" ")
    # We send the plus sign explicitly to test your auto-repair logic
    # Requests library usually handles encoding, but we check the result logic
    r = requests.get(f"{BASE_URL}/messages", params={"from": sender_a})
    data = r.json()
    
    # We expect exactly 2 messages from Sender A
    count = len(data['data'])
    if count == 2:
        print("PASSED (Found exactly 2 messages)")
    else:
        print(f"FAILED (Expected 2, found {count})")

    # --- TEST 4: Ordering (Time Ascending) ---
    print("4. Testing Ordering (Oldest to Newest)...", end=" ")
    r = requests.get(f"{BASE_URL}/messages?limit=100")
    msgs = r.json()['data']
    
    # Check if timestamps are sorted
    is_sorted = True
    for i in range(len(msgs) - 1):
        if msgs[i]['ts'] > msgs[i+1]['ts']:
            is_sorted = False
            break
            
    if is_sorted:
        print("PASSED")
    else:
        print("FAILED (Messages are not sorted by TS Ascending)")

    print("--------------------------------\n")

# if __name__ == "__main__":
#     run_tests()