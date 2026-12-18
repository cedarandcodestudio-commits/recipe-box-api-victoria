import time
import httpx

BASE_URL = "http://127.0.0.1:5001/nutrition/"

def fetch(client, ingredient):
    response = client.get(BASE_URL + ingredient)
    response.raise_for_status()
    return response.json()

def run_series(label, ingredients):
    with httpx.Client() as client:
        start = time.perf_counter()
        for ingredient in ingredients:
            fetch(client, ingredient)
        end = time.perf_counter()
    print(f"{label} total: {end - start:.2f}s")

run_series("one-call", ["eggs"])
run_series("three-call", ["milk", "rice", "flour"])
run_series("five-call", ["butter", "sugar", "chicken", "tomato", "onion"])