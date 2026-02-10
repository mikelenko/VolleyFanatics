"""
Migration: Clean up simple_rotations table

Changes:
1. Remove unused columns: event_id, score_home, score_away, team_name
2. Rename 'id' to 'simple_rotation_id'
3. Recreate simple_rotations_readable VIEW with same column name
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
    
    print("Starting simple_rotations cleanup migration...")
    
    # Step 1: Create new table with clean schema
    print("Creating new table with clean schema...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS simple_rotations_new (
            simple_rotation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id INTEGER,
            match_external_id TEXT,
            set_number INTEGER,
            rally_number INTEGER,
            team_id INTEGER,
            serving_team_id INTEGER,
            serving_player_id INTEGER,
            is_serving BOOLEAN DEFAULT 1,
            p1 INTEGER,
            p2 INTEGER,
            p3 INTEGER,
            p4 INTEGER,
            p5 INTEGER,
            p6 INTEGER,
            season TEXT,
            validation TEXT,
            rotations_needed INTEGER DEFAULT 0
        )
    """)
    
    # Step 2: Copy data from old table to new
    print("Copying data to new table...")
    cursor.execute("""
        INSERT INTO simple_rotations_new 
        (simple_rotation_id, match_id, match_external_id, set_number, rally_number, 
         team_id, serving_team_id, serving_player_id, is_serving,
         p1, p2, p3, p4, p5, p6, season, validation, rotations_needed)
        SELECT 
            id, match_id, match_external_id, set_number, rally_number,
            team_id, serving_team_id, serving_player_id, is_serving,
            p1, p2, p3, p4, p5, p6, season, validation, rotations_needed
        FROM simple_rotations
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 3: Drop VIEW first (it depends on old table)
    print("Dropping VIEW before table replacement...")
    cursor.execute("DROP VIEW IF EXISTS simple_rotations_readable")
    
    # Step 4: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE simple_rotations")
    cursor.execute("ALTER TABLE simple_rotations_new RENAME TO simple_rotations")
    
    # Step 4: Recreate VIEW with new column name
    print("Recreating simple_rotations_readable VIEW...")
    cursor.execute("DROP VIEW IF EXISTS simple_rotations_readable")
    
    cursor.execute("""
        CREATE VIEW simple_rotations_readable AS
        SELECT 
            sr.simple_rotation_id,
            sr.match_id,
            sr.match_external_id,
            sr.set_number,
            sr.rally_number,
            sr.team_id,
            t.name as team_name,
            sr.serving_team_id,
            sr.serving_player_id,
            p_server.name as server_name,
            sr.is_serving,
            sr.p1, p1.name as p1_name,
            sr.p2, p2.name as p2_name,
            sr.p3, p3.name as p3_name,
            sr.p4, p4.name as p4_name,
            sr.p5, p5.name as p5_name,
            sr.p6, p6.name as p6_name,
            sr.season,
            sr.validation,
            sr.rotations_needed
        FROM simple_rotations sr
        LEFT JOIN teams t ON sr.team_id = t.team_id
        LEFT JOIN players p_server ON sr.serving_player_id = p_server.player_id
        LEFT JOIN players p1 ON sr.p1 = p1.player_id
        LEFT JOIN players p2 ON sr.p2 = p2.player_id
        LEFT JOIN players p3 ON sr.p3 = p3.player_id
        LEFT JOIN players p4 ON sr.p4 = p4.player_id
        LEFT JOIN players p5 ON sr.p5 = p5.player_id
        LEFT JOIN players p6 ON sr.p6 = p6.player_id
    """)
    
    conn.commit()
    conn.close()
    
    print("Migration completed successfully!")
    print("Removed columns: event_id, score_home, score_away, team_name")
    print("Renamed: id -> simple_rotation_id")


if __name__ == '__main__':
    run_migration()
