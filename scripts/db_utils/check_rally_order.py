import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def check_rally_order():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Find a rally with multiple events
    cursor.execute("""
        SELECT match_id, set_number, rally_number, count(*) as cnt
        FROM events
        WHERE event_number_in_rally IS NOT NULL
        GROUP BY match_id, set_number, rally_number
        HAVING cnt > 3
        LIMIT 1
    """)
    rally = cursor.fetchone()
    
    if not rally:
        print("No suitable rally found.")
        return

    print(f"Checking Match {rally['match_id']}, Set {rally['set_number']}, Rally {rally['rally_number']}")
    
    cursor.execute("""
        SELECT event_number_in_rally, action_type, description, result
        FROM events
        WHERE match_id = ? AND set_number = ? AND rally_number = ?
        ORDER BY event_number_in_rally ASC
    """, (rally['match_id'], rally['set_number'], rally['rally_number']))
    
    events = cursor.fetchall()
    for ev in events:
        print(f"#{ev['event_number_in_rally']}: {ev['action_type']} ({ev['description']})")

    conn.close()

if __name__ == "__main__":
    check_rally_order()
