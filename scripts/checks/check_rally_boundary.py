import sqlite3
import os

DB_PATH = os.path.join('data', 'volley_fanatics.db')

def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("--- Events Sequence (Set 1, Start) ---")
    # Get first 30 events of Set 1
    rows = c.execute("""
        SELECT id, set_number, rally_number, event_number_in_rally, action_type, description, player_name 
        FROM events 
        WHERE match_id=1 AND set_number=1 
        ORDER BY id 
        LIMIT 30
    """).fetchall()
    
    for r in rows:
        print(f"ID: {r[0]} | R{r[2]}:{r[3]} | {r[4]} ({r[5]}) - {r[6]}")

    conn.close()

if __name__ == "__main__":
    main()
