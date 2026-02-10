import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def check_duplicates():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("Checking for rallies with multiple 'Zdobywa punkt' events...")
    
    cursor.execute("""
        SELECT match_id, set_number, rally_number, COUNT(*) as count
        FROM events 
        WHERE description LIKE '%Zdobywa punkt%'
        GROUP BY match_id, set_number, rally_number
        HAVING count > 1
    """)
    
    rows = cursor.fetchall()
    if not rows:
        print("No duplicates found.")
    else:
        print(f"Found {len(rows)} rallies with duplicates.")
        for row in rows[:5]:
            print(f"Match {row['match_id']}, Set {row['set_number']}, Rally {row['rally_number']}: {row['count']} events")
            
            # Print the events
            cursor.execute("""
                SELECT team_name, description, event_number_in_rally
                FROM events
                WHERE match_id = ? AND set_number = ? AND rally_number = ? AND description LIKE '%Zdobywa punkt%'
            """, (row['match_id'], row['set_number'], row['rally_number']))
            
            for ev in cursor.fetchall():
                print(f"  - [{ev['team_name']}] {ev['description']} (#{ev['event_number_in_rally']})")

    conn.close()

if __name__ == "__main__":
    check_duplicates()
