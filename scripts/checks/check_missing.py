import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')
cursor = conn.cursor()

query = """
    SELECT id, external_id, status, match_url, widget_url
    FROM matches 
    WHERE status='FINISHED' 
      AND id NOT IN (SELECT DISTINCT match_id FROM events)
"""

cursor.execute(query)
rows = cursor.fetchall()

print(f"Matches without events: {len(rows)}")
for r in rows:
    print(f"ID: {r[0]}, Ext: {r[1]}, Status: {r[2]}, Widget: {r[3]}")
    
conn.close()
