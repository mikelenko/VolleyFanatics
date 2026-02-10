import sqlite3
import pandas as pd

costs = set()
conn = sqlite3.connect('data/volley_fanatics.db')
query = "SELECT DISTINCT action_type, result FROM events"
df = pd.read_sql_query(query, conn)
conn.close()

print(df.to_string())
