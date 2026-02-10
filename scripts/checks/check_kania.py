import sqlite3
import os

DB_PATH = 'data/volley_fanatics.db'

def check_kania():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name, position FROM players WHERE name LIKE '%Kania%'")
    rows = cursor.fetchall()
    print(f"Found {len(rows)} players matching 'Kania':")
    for r in rows:
        print(f"Name: '{r[0]}', Position: '{r[1]}'")
    conn.close()

if __name__ == "__main__":
    check_kania()
