"""
Migration: Add season column to all tables and populate with 2025/2026
"""
import sqlite3

SEASON = "2025/2026"
DB_PATH = 'data/volley_fanatics.db'

def run_migration():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print(f"=== Adding season column to all tables (value: {SEASON}) ===\n")
    
    # Tables that need season column (excluding admin_users which doesn't need it)
    tables_to_update = [
        ('events', 'match_id'),
        ('set_lineups', 'match_id'),
        ('simple_rotations', 'match_id'),
        ('scrape_jobs', None),  # Admin table
    ]
    
    for table, match_col in tables_to_update:
        print(f"Processing {table}...")
        
        # Check if season column exists
        c.execute(f"PRAGMA table_info({table})")
        cols = [r[1] for r in c.fetchall()]
        
        if 'season' in cols:
            print(f"  -> Column already exists")
        else:
            print(f"  -> Adding column...")
            c.execute(f"ALTER TABLE {table} ADD COLUMN season TEXT")
        
        # Update with season value
        c.execute(f"UPDATE {table} SET season = ? WHERE season IS NULL", (SEASON,))
        print(f"  -> Updated {c.rowcount} rows")
    
    conn.commit()
    conn.close()
    
    print("\n=== Migration complete! ===")

if __name__ == "__main__":
    run_migration()
