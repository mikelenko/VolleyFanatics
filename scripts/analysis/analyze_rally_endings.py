import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')

# Analyze rally endings
query = """
SELECT action_type, result, COUNT(*) as count 
FROM events 
WHERE result IN ('POINT', 'ERROR') 
GROUP BY action_type, result 
ORDER BY count DESC
"""

df = pd.read_sql_query(query, conn)
print("=== Rally Endings (POINT/ERROR) ===")
print(df.to_string())
print(f"\nTotal rally endings: {df['count'].sum()}")

# Also check what percentage each represents
df['percentage'] = (df['count'] / df['count'].sum() * 100).round(2)
print("\n=== With Percentages ===")
print(df.to_string())

conn.close()
