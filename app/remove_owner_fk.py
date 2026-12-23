import sqlite3

conn = sqlite3.connect("recipes.db")
before = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]

conn.executescript("""
BEGIN;
CREATE TABLE recipes_new (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE,
    ingredients TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    owner_id INTEGER NOT NULL
);
INSERT INTO recipes_new (id, title, ingredients, instructions, is_public, owner_id)
    SELECT id, title, ingredients, instructions, is_public, owner_id FROM recipes;
DROP TABLE recipes;
ALTER TABLE recipes_new RENAME TO recipes;
COMMIT;
""")

after = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
links = conn.execute("PRAGMA foreign_key_list(recipes)").fetchall()
print("Recipes before:", before, "| after:", after)
print("Foreign keys left:", links)
conn.close()