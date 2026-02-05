
import requests
import json
import time

URL = "http://localhost:8000/vici/event"

def test_connection():
    try:
        print(f"Testing connection to {URL}...")
        payload = {
            "event_type": "TEST_PING",
            "data": {"msg": "Hello form python check"},
            "source": "debugger"
        }
        res = requests.post(URL, json=payload, timeout=2)
        print(f"Status: {res.status_code}")
        print(f"Response: {res.text}")
        if res.status_code == 200:
            print("✅ Gateway is UP and reachable.")
        else:
            print("⚠️ Gateway returned error.")
            
    except Exception as e:
        print(f"❌ Gateway UNREACHABLE: {e}")
        print("This means the Python server (gateway.py) is NOT running or listening.")

if __name__ == "__main__":
    test_connection()
