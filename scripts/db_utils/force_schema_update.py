import sqlite3
import shutil
import os
import time

DB_PATH = 'data/volley_fanatics.db'
TEMP_DB_PATH = 'volley_fanatics_temp.db'

def force_update_schema():
    print(f"Copying {DB_PATH} to {TEMP_DB_PATH}...")
    try:
        shutil.copyfile(DB_PATH, TEMP_DB_PATH)
    except PermissionError:
        print("Error: Cannot copy database file. It might be in use.")
        return

    print("Connecting to temp database...")
    conn = sqlite3.connect(TEMP_DB_PATH)
    cursor = conn.cursor()
    
    try:
        print("Adding widget_url column...")
        cursor.execute("ALTER TABLE matches ADD COLUMN widget_url TEXT")
        conn.commit()
        print("Column added to temp DB.")
    except sqlite3.OperationalError as e:
        print(f"Error modifying temp DB: {e}")
    finally:
        conn.close()
        
    print("Replacing original database...")
    try:
        shutil.move(TEMP_DB_PATH, DB_PATH)
        print("Database replaced successfully.")
    except PermissionError:
        print("Error: Cannot replace database file. It is still in use by another process.")
        # Clean up
        if os.path.exists(TEMP_DB_PATH):
            os.remove(TEMP_DB_PATH)

if __name__ == "__main__":
    force_update_schema()
