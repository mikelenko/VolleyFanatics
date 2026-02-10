import sqlite3
import os

db_path = 'data/volley_fanatics.db'

def migrate():
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check if column exists
    cursor.execute("PRAGMA table_info(matches)")
    columns = [info[1] for info in cursor.fetchall()]
    
    if 'stage' not in columns:
        print("Adding 'stage' column to matches table...")
        cursor.execute("ALTER TABLE matches ADD COLUMN stage TEXT")
        conn.commit()
        print("Column added successfully.")
    else:
        print("'stage' column already exists.")
        
    conn.close()

if __name__ == "__main__":
    migrate()
