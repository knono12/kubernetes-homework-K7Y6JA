import os
import time
import socket
import requests
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, jsonify

app = Flask(__name__)

# 1. RÉSZ: A WEBSZERVER (server mód)

@app.route("/api/message")
def message():
    return {
        "message": "Hello from Python v2.0!",
        "application": "Kubernetes homework"
    }

@app.route("/api/info")
def info():
    return {
        "hostname": socket.gethostname(),
        "version": "2.0"
    }

@app.route("/api/compute")
def compute():
    seconds = min(float(request.args.get("seconds", 5)), 15.0)
    start = time.time()
    n = 2
    primes = 0

    while time.time() - start < seconds:
        # n prímszám-e?
        if all(n % i != 0 for i in range(2, int(n ** 0.5) + 1)):
            primes += 1
        n += 1

    return jsonify({
        "hostname": socket.gethostname(),
        "execution time": round(time.time() - start, 2),
        "calculation": "prime numbers",
        "result": primes
    })

@app.route("/health")
def health():
    return "OK", 200

# 2. RÉSZ: A TERHELÉSGENERÁTOR (load-generator mód)

def run_load_generator():
    url = os.getenv("BACKEND_URL", "http://python-backend:5000").rstrip("/")
    interval = float(os.getenv("REQUEST_INTERVAL", "1"))
    duration = int(os.getenv("COMPUTE_DURATION", "5"))
    concurrent = int(os.getenv("CONCURRENT_REQUESTS", "3"))

    def send_one(_):
        try:
            r = requests.get(f"{url}/api/compute?seconds={duration}", timeout=duration + 10)
            print(f"OK {r.status_code}: {r.text.strip()}", flush=True)
        except Exception as e:
            print(f"HIBA: {e}", flush=True)

    while True:
        with ThreadPoolExecutor(max_workers=concurrent) as pool:
            list(pool.map(send_one, range(concurrent)))
        time.sleep(interval)

# 3. RÉSZ: A KAPCSOLÓ

if __name__ == "__main__":
    if os.getenv("APP_MODE", "server") == "load-generator":
        run_load_generator()
    else:
        app.run(host="0.0.0.0", port=5000)
