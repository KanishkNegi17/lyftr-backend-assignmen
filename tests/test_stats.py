import requests
import json
import uuid
import hmac
import hashlib
import time

# --- CONFIGURATION ---
BASE_URL = "http://127.0.0.1:8000"
SECRET = "mysecretkey123"  # Must match the WEBHOOK_SECRET in docker-compose.yml

def insert_msg(sender, ts="2025-01-01T12:00:00Z"):
    """Helper to insert a valid message via webhook for testing."""
    payload = {
        "message_id": str(uuid.uuid4()),
        "from": sender,
        "to": "+1234567890",
        "text": "Stats Audit Message",
        "ts": ts
    }
    payload_str = json.dumps(payload)
    # generate valid signature
    sig = hmac.new(SECRET.encode(), payload_str.encode(), hashlib.sha256).hexdigest()
    
    # Send request
    requests.post(f"{BASE_URL}/webhook", data=payload_str, headers={"X-Signature": sig})

def test_stats():
    print("--- RUNNING FULL STATS AUDIT ---")

    # 1. SEED DATA
    # We add known data to ensure the math works
    print("1. Seeding data for audit...", end=" ")
    insert_msg("+1110001111", ts="2025-01-01T10:00:00Z") # Sender A (Earliest)
    insert_msg("+1110001111", ts="2025-01-02T10:00:00Z") # Sender A
    insert_msg("+2220002222", ts="2025-01-03T10:00:00Z") # Sender B (Latest)
    
    time.sleep(1) # Allow DB to commit
    print("DONE")

    # 2. FETCH STATS
    print("2. Fetching Stats...", end=" ")
    r = requests.get(f"{BASE_URL}/stats")
    if r.status_code != 200:
        print(f"FAILED (Status: {r.status_code})")
        return
    
    stats = r.json()
    print("SUCCESS")
    # print(json.dumps(stats, indent=2)) # Uncomment to see full JSON

    # --- CHECK 1: Senders Count Logic ---
    # Does 'senders_count' match the actual number of senders in the list?
    print("\n3. Verifying 'senders_count' matches list size...", end=" ")
    reported_sender_count = stats.get('senders_count', 0)
    actual_list_len = len(stats.get('messages_per_sender', []))
    
    if reported_sender_count == actual_list_len:
        print(f"PASSED (Count: {reported_sender_count})")
    else:
        print(f"FAILED (Reported {reported_sender_count} but found {actual_list_len} items in list)")

    # --- CHECK 2: Total Sum Logic ---
    # Do the individual counts of every sender add up to the Global Total?
    print("4. Verifying sender counts sum up to 'total_messages'...", end=" ")
    reported_total = stats.get('total_messages', 0)
    
    # Manual Sum Calculation
    calculated_sum = 0
    for item in stats.get('messages_per_sender', []):
        calculated_sum += item['count']
    
    if reported_total == calculated_sum:
        print(f"PASSED (Sum: {calculated_sum})")
    else:
        print(f"FAILED (Global Total {reported_total} != Sum of parts {calculated_sum})")

    # --- CHECK 3: Timestamp Logic ---
    # Is the first message BEFORE the last message?
    print("5. Verifying Timestamp logic...", end=" ")
    first_ts = stats.get('first_message_ts')
    last_ts = stats.get('last_message_ts')

    if first_ts and last_ts:
        if first_ts <= last_ts:
            print("PASSED (Time flows forward)")
        else:
            print(f"FAILED (First {first_ts} is AFTER Last {last_ts})")
    else:
        print("SKIPPED (Not enough data)")

    print("\n--------------------------------")
    print("If all PASSED above, your /stats endpoint is perfect.")
    print("--------------------------------\n")

# if __name__ == "__main__":
#     run_tests()