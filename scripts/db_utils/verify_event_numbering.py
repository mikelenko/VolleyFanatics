import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def check_events():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("Checking events with 'Zdobywa punkt' in description...")
    cursor.execute("""
        SELECT id, description, event_number_in_rally, action_type
        FROM events 
        WHERE description LIKE '%Zdobywa punkt%'
        LIMIT 20
    """)
    
    rows = cursor.fetchall()
    if not rows:
        print("No events found with 'Zdobywa punkt'.")
    
    for row in rows:
        print(f"ID: {row['id']}, Desc: {row['description']}, EventNum: {row['event_number_in_rally']}, Type: {row['action_type']}")

    print("\nChecking if any 'Zdobywa punkt' event has a number...")
    cursor.execute("""
        SELECT count(*) as count
        FROM events 
        WHERE description LIKE '%Zdobywa punkt%' AND event_number_in_rally IS NOT NULL
    """)
    count = cursor.fetchone()['count']
    print(f"Count of 'Zdobywa punkt' events with event_number_in_rally: {count}")

    conn.close()

if __name__ == "__main__":
    check_events()
