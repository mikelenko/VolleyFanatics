import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')
cursor = conn.cursor()

print("--- TABLES ---")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print(tables)

for t in ['matches']:
    print(f"\n--- {t.upper()} SCHEMA ---")
    try:
        cursor.execute(f"PRAGMA table_info({t})")
        cols = cursor.fetchall()
        for c in cols:
            print(c)
    except Exception as e:
        print(e)
        
conn.close()
