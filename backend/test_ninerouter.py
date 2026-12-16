
import os
import json
import urllib.request
import urllib.error
import time
from dotenv import load_dotenv

load_dotenv('.env')

base = os.getenv(
    'NINEROUTER_BASE_URL',
    'http://localhost:20128/v1'
).rstrip('/')

key = os.getenv('NINEROUTER_API_KEY', 'sk-9router')
model = 'gemini/gemini-3.6-flash'

print("========== CONFIG ==========")
print("BASE URL:", base)
print("MODEL:", model)
print("API KEY:", "Loaded" if key else "Missing")

payload = json.dumps({
    'model': model,
    'messages': [
        {'role': 'user', 'content': 'ping'}
    ],
    'max_tokens': 3
}).encode('utf-8')

req = urllib.request.Request(
    f'{base}/chat/completions',
    data=payload,
    headers={
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
)

t0 = time.time()

try:
    print("\nSending request...")

    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
        elapsed = time.time() - t0

        print("\n========== RESPONSE ==========")
        print("HTTP STATUS:", r.status)
        print("TIME:", round(elapsed, 2), "seconds")
        print("CONTENT TYPE:", r.headers.get('Content-Type'))
        print("BODY LENGTH:", len(raw))
        print("RAW BODY:", repr(raw[:2000]))

        if not raw.strip():
            print("\nERROR: Server returned EMPTY response body")
            raise SystemExit(1)

        try:
            res = json.loads(raw.decode('utf-8'))

            print("\n========== RESULT ==========")
            print("PING OK!")
            print(
                "CONTENT:",
                res.get('choices', [{}])[0]
                .get('message', {})
                .get('content')
            )

        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            print("\nERROR: Response is not valid JSON")
            print("DETAIL:", repr(e))
            raise SystemExit(1)

except urllib.error.HTTPError as e:
    print("\n========== HTTP ERROR ==========")
    print("STATUS:", e.code)
    print("TIME:", round(time.time() - t0, 2), "seconds")
    print("HEADERS:", dict(e.headers))
    print("BODY:", repr(e.read()[:2000]))
    raise SystemExit(1)

except urllib.error.URLError as e:
    print("\nCONNECTION ERROR:", repr(e.reason))
    raise SystemExit(1)

except Exception as e:
    print("\nFAILED:", repr(e))
    raise SystemExit(1)
