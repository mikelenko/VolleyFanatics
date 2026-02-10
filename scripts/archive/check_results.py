import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')

# Check distinct results for attacks
print("=== Distinct ATTACK results ===")
df = pd.read_sql('SELECT DISTINCT result FROM events WHERE action_type = "ATTACK"', conn)
print(df)

# Also check vis_class patterns for attacks
print("\n=== ATTACK vis_class patterns ===")
df2 = pd.read_sql('''
    SELECT vis_class, result, COUNT(*) as cnt 
    FROM events 
    WHERE action_type = 'ATTACK' 
    GROUP BY vis_class, result 
    ORDER BY cnt DESC
''', conn)
print(df2.to_string())

conn.close()
