import os
import uuid

import httpx
from dotenv import load_dotenv

load_dotenv(".env")
USERS = "http://127.0.0.1:5001"
RECIPES = "http://127.0.0.1:5002"
SERVICE = {"X-Internal-Service-Token": os.environ["INTERNAL_SERVICE_TOKEN"]}
run = uuid.uuid4().hex[:8]
unchanged = []


def check(name, resp, expected):
    ok = resp.status_code == expected
    unchanged.append(ok)
    print("PASS" if ok else "FAIL", resp.status_code, name)
    return resp


a = {"username": f"reg_a_{run}", "password": "pass-a-123"}
b = {"username": f"reg_b_{run}", "password": "pass-b-123"}

check("register new user", httpx.post(f"{USERS}/register", json=a), 201)
httpx.post(f"{USERS}/register", json=b)
check("register duplicate username", httpx.post(f"{USERS}/register", json=a), 409)
check("register missing fields", httpx.post(f"{USERS}/register", json={}), 400)

login = check("login", httpx.post(f"{USERS}/login", json=a), 200)
check("login wrong password",
      httpx.post(f"{USERS}/login", json={**a, "password": "wrong"}), 401)
login_b = httpx.post(f"{USERS}/login", json=b)

owner = {**SERVICE, "Authorization": "Bearer " + login.json()["token"]}
other = {**SERVICE, "Authorization": "Bearer " + login_b.json()["token"]}
recipe = {"title": f"Regression {run}", "ingredients": "water"}
url = f"{RECIPES}/recipes"

check("create without login", httpx.post(url, json=recipe, headers=SERVICE), 401)
made = check("create recipe", httpx.post(url, json=recipe, headers=owner), 201)
one = f"{url}/{made.json()['id']}"
check("create duplicate title", httpx.post(url, json=recipe, headers=owner), 409)
check("create missing fields",
      httpx.post(url, json={"title": "x"}, headers=owner), 400)
check("get one recipe", httpx.get(one, headers=owner), 200)
check("get missing recipe", httpx.get(f"{url}/999999", headers=owner), 404)
check("owner edits", httpx.patch(one, json={"instructions": "Boil."}, headers=owner), 200)
check("non-owner edit blocked",
      httpx.patch(one, json={"instructions": "No."}, headers=other), 403)
check("non-owner delete blocked", httpx.delete(one, headers=other), 403)

print("CHANGED", httpx.get(url).status_code, "list recipes without login (was 200)")
print("CHANGED", httpx.get(one).status_code, "get one recipe without login (was 200)")

check("owner deletes", httpx.delete(one, headers=owner), 204)
print(f"\nUnchanged: {sum(unchanged)} of {len(unchanged) + 2}")