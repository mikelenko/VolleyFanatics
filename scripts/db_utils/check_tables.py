import sqlite3
import os

db_path = 'volley_fanatics.db'

print(f'File exists: {os.path.exists(db_path)}')
print(f'File size: {os.path.getsize(db_path):,} bytes')
print()

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all tables and views
cursor.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY type, name")
items = cursor.fetchall()

print(f'Total items: {len(items)}\n')

tables = [item[0] for item in items if item[1] == 'table']
views = [item[0] for item in items if item[1] == 'view']

print(f'TABLES ({len(tables)}):')
for table in tables:
    print(f'  - {table}')

print(f'\nVIEWS ({len(views)}):')
for view in views:
    print(f'  - {view}')

conn.close()
