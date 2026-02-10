"""
Migration: Rename set_lineups id column and create readable VIEW

Changes:
1. Rename 'id' to 'set_lineup_id' in set_lineups table
2. Create set_lineups_readable VIEW with player and team names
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
    
    print("Starting set_lineups migration...")
    
    # Step 1: Create new table with renamed column
    print("Creating new table with set_lineup_id...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS set_lineups_new (
            set_lineup_id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id INTEGER,
            match_external_id TEXT,
            set_number INTEGER,
            team_id INTEGER,
            player_id INTEGER,
            position INTEGER,
            season TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(player_id) REFERENCES players(id)
        )
    """)
    
    # Step 2: Copy data from old table to new
    print("Copying data to new table...")
    cursor.execute("""
        INSERT INTO set_lineups_new 
        (set_lineup_id, match_id, match_external_id, set_number, team_id, 
         player_id, position, season, created_at)
        SELECT 
            id, match_id, match_external_id, set_number, team_id,
            player_id, position, season, created_at
        FROM set_lineups
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 3: Drop VIEW if exists (might reference old table)
    print("Dropping any existing VIEW...")
    cursor.execute("DROP VIEW IF EXISTS set_lineups_readable")
    
    # Step 4: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE set_lineups")
    cursor.execute("ALTER TABLE set_lineups_new RENAME TO set_lineups")
    
    # Step 5: Create readable VIEW
    print("Creating set_lineups_readable VIEW...")
    cursor.execute("""
        CREATE VIEW set_lineups_readable AS
        SELECT 
            sl.set_lineup_id,
            sl.match_id,
            sl.match_external_id,
            sl.set_number,
            sl.team_id,
            t.name as team_name,
            sl.player_id,
            p.name as player_name,
            p.position as player_position,
            p.jersey_number,
            sl.position as lineup_position,
            sl.season,
            sl.created_at
        FROM set_lineups sl
        LEFT JOIN teams t ON sl.team_id = t.team_id
        LEFT JOIN players p ON sl.player_id = p.player_id
    """)
    
    conn.commit()
    conn.close()
    
    print("Migration completed successfully!")
    print("Renamed: id -> set_lineup_id")
    print("Created: set_lineups_readable VIEW")


if __name__ == '__main__':
    run_migration()
