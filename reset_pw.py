import sqlite3
from werkzeug.security import generate_password_hash

db = sqlite3.connect("recipes.db")
db.execute("UPDATE users SET password_hash=? WHERE username='alice'", (generate_password_hash("alice123"),))
db.execute("UPDATE users SET password_hash=? WHERE username='bob'", (generate_password_hash("bob123"),))
db.commit()
print("done")
