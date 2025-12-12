import requests
import json

def test_expiry_api():
    url = "http://localhost:5000/api/v1/option-chain/expiry-list"
    payload = {
        "symbol": "NIFTY",
        "underlying_scrip": 13,
        "underlying_seg": "IDX_I"
    }
    
    try:
        print(f"Calling {url} with {payload}")
        resp = requests.post(url, json=payload)
        print(f"Status: {resp.status_code}")
        print(f"Response: {resp.json()}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_expiry_api()
