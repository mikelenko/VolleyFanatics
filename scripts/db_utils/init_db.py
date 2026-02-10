import sqlite3
import os

DB_NAME = "data/volley_fanatics.db"
SCHEMA_FILE = "schema_sqlite.sql"

def init_db():
    if os.path.exists(DB_NAME):
        print(f"Database {DB_NAME} already exists.")
        # Optional: os.remove(DB_NAME) to reset
    
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    with open(SCHEMA_FILE, 'r') as f:
        schema = f.read()
        
    try:
        cursor.executescript(schema)
        print("Database initialized successfully.")
    except Exception as e:
        print(f"Error initializing database: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()
