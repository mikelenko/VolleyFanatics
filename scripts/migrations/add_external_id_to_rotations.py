"""
Migration: Add match_external_id to rotation tables and create/update readable tables.

Affected tables:
- simple_rotations: Add match_external_id column
- rotation_stats: Add match_external_id column  
- set_lineup_readable: Create/ensure has match_external_id
- simple_rotation_readable: Create/ensure has match_external_id
"""
import sqlite3
import os

# scripts/migrations -> scripts -> root
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def run_migration():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("=== Migration: Adding match_external_id to rotation tables ===\n")
    
    # 1. Add match_external_id to simple_rotations
    print("1. Adding match_external_id to simple_rotations...")
    try:
        c.execute("ALTER TABLE simple_rotations ADD COLUMN match_external_id TEXT")
        print("   Column added.")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("   Column already exists.")
        else:
            raise
    
    # Populate from matches table
    print("   Populating values from matches table...")
    c.execute("""
        UPDATE simple_rotations 
        SET match_external_id = (
            SELECT m.external_id FROM matches m WHERE m.id = simple_rotations.match_id
        )
        WHERE match_external_id IS NULL
    """)
    print(f"   Updated {c.rowcount} rows.")
    
    # 2. Add match_external_id to rotation_stats
    print("\n2. Adding match_external_id to rotation_stats...")
    try:
        c.execute("ALTER TABLE rotation_stats ADD COLUMN match_external_id TEXT")
        print("   Column added.")
    except sqlite3.OperationalError as e:
        if "duplicate column" in str(e).lower():
            print("   Column already exists.")
        else:
            raise
    
    # rotation_stats aggregates across matches so we skip population for now
    
    # 3. Create set_lineup_readable view/table
    print("\n3. Creating/updating set_lineup_readable table...")
    c.execute("DROP TABLE IF EXISTS set_lineup_readable")
    c.execute("""
        CREATE TABLE set_lineup_readable AS
        SELECT 
            sl.id,
            sl.match_id,
            m.external_id as match_external_id,
            m.date as match_date,
            sl.set_number,
            t.name as team_name,
            t.id as team_id,
            sl.position,
            p.name as player_name,
            p.jersey_number,
            sl.created_at
        FROM set_lineups sl
        JOIN matches m ON sl.match_id = m.id
        JOIN teams t ON sl.team_id = t.id
        LEFT JOIN players p ON sl.player_id = p.id
    """)
    c.execute("SELECT COUNT(*) FROM set_lineup_readable")
    print(f"   Created with {c.fetchone()[0]} rows.")
    
    # 4. Create simple_rotation_readable table
    print("\n4. Creating/updating simple_rotation_readable table...")
    c.execute("DROP TABLE IF EXISTS simple_rotation_readable")
    c.execute("""
        CREATE TABLE simple_rotation_readable AS
        SELECT 
            sr.id,
            sr.match_id,
            m.external_id as match_external_id,
            m.date as match_date,
            sr.set_number,
            sr.rally_number,
            sr.team_name,
            sr.team_id,
            sr.score_home,
            sr.score_away,
            p1.name as p1_name, sr.p1 as p1_number,
            p2.name as p2_name, sr.p2 as p2_number,
            p3.name as p3_name, sr.p3 as p3_number,
            p4.name as p4_name, sr.p4 as p4_number,
            p5.name as p5_name, sr.p5 as p5_number,
            p6.name as p6_name, sr.p6 as p6_number,
            sp.name as serving_player_name
        FROM simple_rotations sr
        JOIN matches m ON sr.match_id = m.id
        LEFT JOIN players p1 ON p1.team_id = sr.team_id AND p1.jersey_number = sr.p1
        LEFT JOIN players p2 ON p2.team_id = sr.team_id AND p2.jersey_number = sr.p2
        LEFT JOIN players p3 ON p3.team_id = sr.team_id AND p3.jersey_number = sr.p3
        LEFT JOIN players p4 ON p4.team_id = sr.team_id AND p4.jersey_number = sr.p4
        LEFT JOIN players p5 ON p5.team_id = sr.team_id AND p5.jersey_number = sr.p5
        LEFT JOIN players p6 ON p6.team_id = sr.team_id AND p6.jersey_number = sr.p6
        LEFT JOIN players sp ON sp.id = sr.serving_player_id
    """)
    c.execute("SELECT COUNT(*) FROM simple_rotation_readable")
    print(f"   Created with {c.fetchone()[0]} rows.")
    
    conn.commit()
    conn.close()
    
    print("\n=== Migration complete! ===")

if __name__ == "__main__":
    run_migration()
