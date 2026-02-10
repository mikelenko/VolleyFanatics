import sqlite3
import sys
import os
from rotation_tracker import RotationTracker

# Add parent directory to path to import utils if needed
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def get_all_sets(conn):
    """
    Returns a list of (match_id, set_number) tuples for all sets that have lineup data.
    """
    cursor = conn.cursor()
    cursor.execute("""
        SELECT DISTINCT match_id, set_number 
        FROM set_lineups 
        ORDER BY match_id, set_number
    """)
    return cursor.fetchall()

def main():
    tracker = RotationTracker(DB_PATH)
    sets = get_all_sets(tracker.conn)
    
    print(f"Found {len(sets)} sets to process.")
    
    success_count = 0
    error_count = 0
    
    # Clear existing data before batch run
    tracker.conn.execute("DELETE FROM event_rotations")
    tracker.conn.commit()
    print("Cleared existing event_rotations data.")
    
    for match_id, set_number in sets:
        try:
            tracker.process_set(match_id, set_number)
            success_count += 1
        except Exception as e:
            print(f"ERROR processing Match {match_id}, Set {set_number}: {e}")
            error_count += 1
            
    print(f"\nBatch processing complete.")
    print(f"Success: {success_count}")
    print(f"Errors: {error_count}")
    
    tracker.close()

if __name__ == "__main__":
    main()
