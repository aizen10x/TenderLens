
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "TenderLens_golden.db"

conn = sqlite3.connect(DB_PATH)

tables = conn.execute(
    "SELECT name FROM sqlite_master WHERE type = ?",
    ("table",)
).fetchall()

print("DATABASE:", DB_PATH)
print("\nTABLES CREATED:")

for table in tables:
    print("-", table[0])

print("\nTABLE COUNT:", len(tables))

conn.close()
