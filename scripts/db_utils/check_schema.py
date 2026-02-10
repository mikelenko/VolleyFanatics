import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def check_schema():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(set_lineups)")
    columns = cursor.fetchall()
    print("Columns in set_lineups:")
    for col in columns:
        print(col)
    conn.close()

if __name__ == "__main__":
    check_schema()
