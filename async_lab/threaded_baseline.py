import threading
import time
import httpx

BASE_URL = "http://127.0.0.1:5001/nutrition/"

def fetch(client, ingredient):
    response = client.get(BASE_URL + ingredient)
    response.raise_for_status()
    return response.json()

def run_series_threaded(label, ingredients):
    with httpx.Client() as client:
        start = time.perf_counter()

        threads = []
        for ingredient in ingredients:
            t = threading.Thread(target=fetch, args=(client, ingredient))
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        end = time.perf_counter()
    print(f"{label} threaded total: {end - start:.2f}s")

run_series_threaded("one-call", ["eggs"])
run_series_threaded("three-call", ["milk", "rice", "flour"])
run_series_threaded("five-call", ["butter", "sugar", "chicken", "tomato", "onion"])