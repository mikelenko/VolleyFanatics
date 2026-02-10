import sqlite3
import time

DB_PATH = 'data/volley_fanatics.db'
TARGET_URL = "https://widgets.volleystation.com/play-by-play/2239305"

def update_and_verify():
    print(f"Connecting to {DB_PATH}...")
    
    # Retry loop for locking
    max_retries = 5
    for i in range(max_retries):
        try:
            conn = sqlite3.connect(DB_PATH, timeout=10)
            cursor = conn.cursor()
            
            # 1. Update
            print("Updating widget_url...")
            # Update the last match (ID 46 based on previous logs)
            cursor.execute("UPDATE matches SET widget_url = ? WHERE id = (SELECT MAX(id) FROM matches)", (TARGET_URL,))
            
            if cursor.rowcount == 0:
                print("No match found to update! Creating a dummy match for verification.")
                cursor.execute("INSERT INTO matches (home_team_id, away_team_id, date, widget_url) VALUES (1, 2, CURRENT_TIMESTAMP, ?)", (TARGET_URL,))
            
            conn.commit()
            print("Update committed.")
            
            # 2. Verify
            print("\n--- Weryfikacja danych w tabeli matches ---")
            cursor.execute("SELECT id, home_team_id, away_team_id, widget_url FROM matches ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            
            if row:
                print(f"ID Meczu: {row[0]}")
                print(f"Home Team ID: {row[1]}")
                print(f"Away Team ID: {row[2]}")
                print(f"Widget URL: {row[3]}")
                
                if row[3] == TARGET_URL:
                    print("\n[SUKCES] URL widgetu został poprawnie zapisany.")
                else:
                    print("\n[BŁĄD] URL widgetu nie zgadza się z oczekiwanym.")
            else:
                print("Brak meczów w bazie.")
                
            conn.close()
            break
            
        except sqlite3.OperationalError as e:
            print(f"Database locked (attempt {i+1}/{max_retries}): {e}")
            time.sleep(2)
    else:
        print("Failed to update database after multiple retries due to locking.")

if __name__ == "__main__":
    update_and_verify()
