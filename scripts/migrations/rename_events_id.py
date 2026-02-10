"""
Migration: Rename events.id to event_id with AUTOINCREMENT

Changes:
1. Create new table with event_id as AUTOINCREMENT PRIMARY KEY
2. Copy data (new IDs will be auto-generated)
3. Replace old table
"""

import sqlite3
import os

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'volley_fanatics.db'
)


def run_migration():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Starting events table migration...")
    
    # Step 1: Count rows
    cursor.execute("SELECT COUNT(*) FROM events")
    total = cursor.fetchone()[0]
    print(f"Total events to migrate: {total}")
    
    # Step 2: Create new table with event_id as AUTOINCREMENT PRIMARY KEY
    print("Creating new table with event_id AUTOINCREMENT...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events_new (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id INT,
            match_external_id TEXT,
            set_number INT,
            rally_number INT,
            event_number_in_rally INT,
            event_number_in_set INT,
            player_id INT,
            player_name TEXT,
            player_in_id INT,
            player_in_name TEXT,
            player_out_id INT,
            player_out_name TEXT,
            team_id INT,
            team_name TEXT,
            action_type TEXT,
            result TEXT,
            score_home_at_time INT,
            score_away_at_time INT,
            description TEXT,
            timestamp NUM,
            season TEXT,
            court_side TEXT
        )
    """)
    
    # Step 3: Copy data (excluding old id - new ones will be auto-generated)
    print("Copying data to new table (generating new IDs)...")
    cursor.execute("""
        INSERT INTO events_new 
        (match_id, match_external_id, set_number, rally_number, 
         event_number_in_rally, event_number_in_set,
         player_id, player_name, player_in_id, player_in_name,
         player_out_id, player_out_name, team_id, team_name,
         action_type, result, score_home_at_time, score_away_at_time,
         description, timestamp, season, court_side)
        SELECT 
            match_id, match_external_id, set_number, rally_number,
            event_number_in_rally, event_number_in_set,
            player_id, player_name, player_in_id, player_in_name,
            player_out_id, player_out_name, team_id, team_name,
            action_type, result, score_home_at_time, score_away_at_time,
            description, timestamp, season, court_side
        FROM events
        ORDER BY match_id, set_number, rally_number, event_number_in_rally
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows with new auto-generated IDs")
    
    # Step 4: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE events")
    cursor.execute("ALTER TABLE events_new RENAME TO events")
    
    # Step 5: Recreate index for performance
    print("Creating indexes...")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_match ON events(match_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_match_set ON events(match_id, set_number)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_external ON events(match_external_id)")
    
    conn.commit()
    
    # Verify
    cursor.execute("SELECT COUNT(*) FROM events WHERE event_id IS NOT NULL")
    with_ids = cursor.fetchone()[0]
    print(f"Events with valid event_id: {with_ids}")
    
    conn.close()
    
    print("Migration completed successfully!")
    print("Renamed: id -> event_id (with AUTOINCREMENT)")


if __name__ == '__main__':
    run_migration()
