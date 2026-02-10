"""
Migration: Optimize sequence_occurrences table

Changes:
1. Rename id to sequence_occurrence_id
2. Remove 13 redundant columns (names, dates that can be JOINed)
3. Keep only IDs + computed values
4. Create VIEW for backwards compatibility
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
    
    print("Starting sequence_occurrences optimization...")
    
    # Step 1: Count rows
    cursor.execute("SELECT COUNT(*) FROM sequence_occurrences")
    total = cursor.fetchone()[0]
    print(f"Total occurrences to migrate: {total}")
    
    # Step 2: Create new optimized table
    print("Creating optimized table...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sequence_occurrences_new (
            sequence_occurrence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sequence_id INTEGER NOT NULL,
            player_id INTEGER,
            player_team_id INTEGER,
            match_id INTEGER,
            set_number INTEGER,
            score_home INTEGER,
            score_away INTEGER,
            rally_won_by TEXT,
            setter_position INTEGER,
            event_ids_json TEXT,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(sequence_id) REFERENCES saved_sequences(saved_sequence_id),
            FOREIGN KEY(player_id) REFERENCES players(player_id),
            FOREIGN KEY(player_team_id) REFERENCES teams(team_id),
            FOREIGN KEY(match_id) REFERENCES matches(match_id)
        )
    """)
    
    # Step 3: Copy data
    print("Copying essential columns...")
    cursor.execute("""
        INSERT INTO sequence_occurrences_new 
        (sequence_occurrence_id, sequence_id, player_id, player_team_id, match_id,
         set_number, score_home, score_away, rally_won_by, setter_position, 
         event_ids_json, analyzed_at)
        SELECT 
            id, sequence_id, player_id, player_team_id, match_id,
            set_number, score_home, score_away, rally_won_by, setter_position,
            event_ids_json, analyzed_at
        FROM sequence_occurrences
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 4: Drop old table and rename
    print("Replacing old table...")
    cursor.execute("DROP TABLE sequence_occurrences")
    cursor.execute("ALTER TABLE sequence_occurrences_new RENAME TO sequence_occurrences")
    
    # Step 5: Create indexes
    print("Creating indexes...")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_sequence ON sequence_occurrences(sequence_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_player ON sequence_occurrences(player_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_match ON sequence_occurrences(match_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_team ON sequence_occurrences(player_team_id)")
    
    # Step 6: Create readable VIEW
    print("Creating sequence_occurrences_readable VIEW...")
    cursor.execute("DROP VIEW IF EXISTS sequence_occurrences_readable")
    cursor.execute("""
        CREATE VIEW sequence_occurrences_readable AS
        SELECT 
            so.sequence_occurrence_id,
            so.sequence_id,
            ss.name as sequence_name,
            ss.category as sequence_category,
            so.player_id,
            p.name as player_name,
            p.position as player_position,
            so.player_team_id,
            t.name as player_team_name,
            so.match_id,
            m.match_url_id as match_external_id,
            m.date as match_date,
            m.home_team_id,
            ht.name as home_team_name,
            m.away_team_id,
            at.name as away_team_name,
            m.phase as round_number,
            m.stage as phase,
            m.season,
            so.set_number,
            so.score_home,
            so.score_away,
            so.rally_won_by,
            so.setter_position,
            so.event_ids_json,
            so.analyzed_at
        FROM sequence_occurrences so
        LEFT JOIN saved_sequences ss ON so.sequence_id = ss.saved_sequence_id
        LEFT JOIN players p ON so.player_id = p.player_id
        LEFT JOIN teams t ON so.player_team_id = t.team_id
        LEFT JOIN matches m ON so.match_id = m.match_id
        LEFT JOIN teams ht ON m.home_team_id = ht.team_id
        LEFT JOIN teams at ON m.away_team_id = at.team_id
    """)
    
    conn.commit()
    
    # Step 7: Verify
    cursor.execute("PRAGMA table_info(sequence_occurrences)")
    new_cols = cursor.fetchall()
    print(f"New table has {len(new_cols)} columns (was 26)")
    
    cursor.execute("SELECT COUNT(*) FROM sequence_occurrences")
    final_count = cursor.fetchone()[0]
    print(f"Final row count: {final_count}")
    
    conn.close()
    
    print("\nMigration completed successfully!")
    print("Renamed: id -> sequence_occurrence_id")
    print("Removed 13 redundant columns")
    print("Created VIEW: sequence_occurrences_readable")


if __name__ == '__main__':
    run_migration()
