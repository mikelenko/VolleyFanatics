import sqlite3
import os

DB_PATH = os.path.join('data', 'volley_fanatics.db')

def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("--- Rally Sequence Check (Set 1, Rally 1) ---")
    events = c.execute("""
        SELECT id, event_number_in_rally, action_type, description 
        FROM events 
        WHERE match_id=1 AND set_number=1 AND rally_number=1
        ORDER BY id
    """).fetchall()
    
    for ev in events:
        print(f"ID {ev[0]} | Seq {ev[1]} | {ev[2]}")

    conn.close()

if __name__ == "__main__":
    main()
