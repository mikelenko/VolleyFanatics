"""
Migration: Rename saved_sequences.id to saved_sequence_id

Changes:
1. Rename 'id' to 'saved_sequence_id' in saved_sequences table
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
    
    print("Starting saved_sequences table migration...")
    
    # Step 1: Get current schema
    cursor.execute("PRAGMA table_info(saved_sequences)")
    columns = cursor.fetchall()
    print(f"Current columns: {[c[1] for c in columns]}")
    
    # Step 2: Create new table with renamed column
    print("Creating new table with saved_sequence_id...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_sequences_new (
            saved_sequence_id INTEGER PRIMARY KEY,
            name TEXT UNIQUE NOT NULL,
            category TEXT,
            steps_json TEXT NOT NULL,
            is_public BOOLEAN DEFAULT 1,
            user_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            cached_occurrences INTEGER DEFAULT 0,
            cached_players_json TEXT,
            cache_updated_at DATETIME,
            parent_sequence_id INTEGER DEFAULT NULL,
            dominant_step_index INTEGER DEFAULT 0,
            rally_won_by TEXT DEFAULT 'Any'
        )
    """)
    
    # Step 3: Copy data from old table to new
    print("Copying data to new table...")
    cursor.execute("""
        INSERT INTO saved_sequences_new 
        (saved_sequence_id, name, category, steps_json, is_public, user_id, created_at,
         cached_occurrences, cached_players_json, cache_updated_at, 
         parent_sequence_id, dominant_step_index, rally_won_by)
        SELECT 
            id, name, category, steps_json, is_public, user_id, created_at,
            cached_occurrences, cached_players_json, cache_updated_at,
            parent_sequence_id, dominant_step_index, rally_won_by
        FROM saved_sequences
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 4: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE saved_sequences")
    cursor.execute("ALTER TABLE saved_sequences_new RENAME TO saved_sequences")
    
    conn.commit()
    conn.close()
    
    print("Migration completed successfully!")
    print("Renamed: id -> saved_sequence_id")


if __name__ == '__main__':
    run_migration()
