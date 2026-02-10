import sqlite3
import os

DB_PATH = os.path.join('data', 'volley_fanatics.db')

def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("--- Event Order Check (Rally with multiple events) ---")
    # Find a rally with multiple events
    rally = c.execute("""
        SELECT set_number, rally_number, count(*) as cnt 
        FROM events 
        WHERE match_id=1 AND action_type NOT IN ('LIBERO_REPLACEMENT', 'SUBSTITUTION')
        GROUP BY set_number, rally_number 
        HAVING cnt > 3
        LIMIT 1
    """).fetchone()
    
    if rally:
        set_num, rally_num, cnt = rally
        print(f"Checking Set {set_num}, Rally {rally_num} ({cnt} events):")
        
        events = c.execute("""
            SELECT id, event_number_in_rally, action_type, description, player_name 
            FROM events 
            WHERE match_id=1 AND set_number=? AND rally_number=?
            ORDER BY id
        """, (set_num, rally_num)).fetchall()
        
        for ev in events:
            print(f"ID: {ev[0]} | Seq: {ev[1]} | {ev[2]} ({ev[3]}) - {ev[4]}")
    else:
        print("No suitable rally found.")

    conn.close()

if __name__ == "__main__":
    main()
