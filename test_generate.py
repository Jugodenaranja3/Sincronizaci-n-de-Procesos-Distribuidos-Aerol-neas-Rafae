import urllib.request
import json

url = 'http://localhost:8000/api/v1/flights/generate'
data = json.dumps({
    "origin": "BOG",
    "destination": "MDE",
    "departureDate": "2024-04-15"
}).encode('utf-8')

req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')

try:
    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read().decode())
        print(result)
except Exception as e:
    print(f"Error: {e}")