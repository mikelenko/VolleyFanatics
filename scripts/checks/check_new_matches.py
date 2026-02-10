import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')
cursor = conn.cursor()

ids = [20, 21, 22, 23, 24, 25]
placeholders = ','.join('?' for _ in ids)
query = f"""
    SELECT id, external_id, status, widget_url, 
           (SELECT COUNT(*) FROM events WHERE match_id = matches.id) as event_count
    FROM matches 
    WHERE id IN ({placeholders})
"""

cursor.execute(query, ids)
rows = cursor.fetchall()

print("ID | Ext ID | Status | Widget URL | Events")
print("-" * 60)
for r in rows:
    print(f"{r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]}")
    
conn.close()
