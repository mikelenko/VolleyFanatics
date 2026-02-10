"""
Migration: Rename matches.id to match_id

Changes:
1. Rename 'id' to 'match_id' in matches table
2. Recreate dependent VIEWs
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
    
    print("Starting matches table migration...")
    
    # Step 1: Get current schema
    cursor.execute("PRAGMA table_info(matches)")
    columns = cursor.fetchall()
    print(f"Current columns: {[c[1] for c in columns]}")
    
    # Step 2: Create new table with renamed column
    print("Creating new table with match_id...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS matches_new (
            match_id INTEGER PRIMARY KEY AUTOINCREMENT,
            home_team_id INTEGER,
            away_team_id INTEGER,
            date TIMESTAMP NOT NULL,
            season TEXT,
            status TEXT,
            match_url_id TEXT UNIQUE,
            result_home INTEGER DEFAULT 0,
            result_away INTEGER DEFAULT 0,
            widget_url TEXT,
            match_url TEXT,
            phase TEXT,
            stage TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            data_quality TEXT,
            FOREIGN KEY(home_team_id) REFERENCES teams(team_id),
            FOREIGN KEY(away_team_id) REFERENCES teams(team_id)
        )
    """)
    
    # Step 3: Copy data from old table to new
    print("Copying data to new table...")
    cursor.execute("""
        INSERT INTO matches_new 
        (match_id, home_team_id, away_team_id, date, season, status, match_url_id,
         result_home, result_away, widget_url, match_url, phase, stage, created_at, data_quality)
        SELECT 
            id, home_team_id, away_team_id, date, season, status, match_url_id,
            result_home, result_away, widget_url, match_url, phase, stage, created_at, data_quality
        FROM matches
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 4: Drop all VIEWs that depend on tables
    print("Dropping dependent VIEWs...")
    cursor.execute("DROP VIEW IF EXISTS simple_rotations_readable")
    cursor.execute("DROP VIEW IF EXISTS set_lineups_readable")
    
    # Step 5: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE matches")
    cursor.execute("ALTER TABLE matches_new RENAME TO matches")
    
    # Step 6: Recreate VIEWs
    print("Recreating simple_rotations_readable VIEW...")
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
    
    print("Recreating set_lineups_readable VIEW...")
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
    print("Renamed: id -> match_id")


if __name__ == '__main__':
    run_migration()
