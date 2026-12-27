"""Database: creates the tables and loads the dataset."""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "twiggy.db"

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def seed():
    con = connect()
    for table in ("restaurants", "dishes"):
        rows = json.loads((ROOT / "data" / f"{table}.json").read_text(encoding="utf-8"))
        con.execute(f"DROP TABLE IF EXISTS {table}")
        con.execute(f"CREATE TABLE {table} (id TEXT PRIMARY KEY, data TEXT)")
        con.executemany(f"INSERT INTO {table} VALUES (?, ?)",
                        [(r["id"], json.dumps(r)) for r in rows])
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, profile TEXT);
    CREATE TABLE IF NOT EXISTS tokens(hash TEXT PRIMARY KEY, user_id INT);
    CREATE TABLE IF NOT EXISTS cart(user_id INT, dish_id TEXT, qty INT,
        PRIMARY KEY(user_id, dish_id));
    CREATE TABLE IF NOT EXISTS previews(id TEXT PRIMARY KEY, user_id INT,
        cart TEXT, total INT, expires REAL, used INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INT,
        cart TEXT, total INT, created REAL, cancelled INT DEFAULT 0);
    """)
    con.commit()
    con.close()

if __name__ == "__main__":
    seed()
    print("Database ready")
