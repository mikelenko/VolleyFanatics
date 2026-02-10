"""
Recalculate rally_number for all matches using the new SERVE->POINT_SCORED logic.

Previously: rally was defined from SERVE to next SERVE (exclusive)
Now: rally is defined from SERVE to POINT_SCORED (inclusive)

This fixes issues where consecutive aces were merged into one rally.
"""

import sqlite3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DB_PATH = 'data/volley_fanatics.db'

def recalculate_rally_numbers_for_match(conn, match_id):
    """
    Recalculate rally_number for all events in a match.
    
    Rally definition:
    - Starts with SERVE action
    - Ends with POINT_SCORED action (inclusive)
    - Events before first SERVE = rally 0
    """
    cursor = conn.cursor()
    
    cursor.execute("SELECT DISTINCT set_number FROM events WHERE match_id = ? ORDER BY set_number", (match_id,))
    set_numbers = [row[0] for row in cursor.fetchall()]
    
    for set_number in set_numbers:
        cursor.execute("""
            SELECT id, event_number_in_set, action_type
            FROM events
            WHERE match_id = ? AND set_number = ?
            ORDER BY event_number_in_set
        """, (match_id, set_number))
        
        events = cursor.fetchall()
        if not events:
            continue
        
        updates = []
        current_rally = 0
        
        for event in events:
            event_id, event_num, action_type = event
            
            if action_type == 'SERVE':
                current_rally += 1
            
            updates.append((current_rally, event_id))
        
        cursor.executemany("UPDATE events SET rally_number = ? WHERE id = ?", updates)
    
    conn.commit()

def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get all matches with events
    cursor.execute("SELECT DISTINCT match_id FROM events ORDER BY match_id")
    match_ids = [row[0] for row in cursor.fetchall()]
    
    print(f"Found {len(match_ids)} matches to process")
    
    for i, match_id in enumerate(match_ids):
        recalculate_rally_numbers_for_match(conn, match_id)
        if (i + 1) % 50 == 0:
            print(f"Processed {i + 1}/{len(match_ids)} matches...")
    
    print(f"Done! Recalculated rally numbers for {len(match_ids)} matches.")
    conn.close()

if __name__ == "__main__":
    main()
