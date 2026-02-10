import sqlite3
import shutil
import os

DB_PATH = 'data/volley_fanatics.db'
TEMP_DB_PATH = 'volley_fanatics_temp_url.db'
TARGET_URL = "https://widgets.volleystation.com/play-by-play/2239305"

def force_update_url():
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
        print(f"Updating widget_url to {TARGET_URL}...")
        cursor.execute("UPDATE matches SET widget_url = ? WHERE id = (SELECT MAX(id) FROM matches)", (TARGET_URL,))
        conn.commit()
        print("Update committed to temp DB.")
        
        # Verify in temp DB
        cursor.execute("SELECT id, widget_url FROM matches ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        print(f"Temp DB Verification: ID={row[0]}, URL={row[1]}")
        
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
        if os.path.exists(TEMP_DB_PATH):
            os.remove(TEMP_DB_PATH)

if __name__ == "__main__":
    force_update_url()
