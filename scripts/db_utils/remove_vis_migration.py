"""
Migration script to remove VIS system from the database.
Removes vis_class and vis_weight columns from events table,
and drops VIS rating tables and views.
"""
import sqlite3
import os
import sys

# Add paths for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
root_dir = os.path.dirname(parent_dir)
sys.path.insert(0, root_dir)

from volley import db as volley_db

DB_PATH = volley_db.DEFAULT_DB_PATH


def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Error: Database not found at {DB_PATH}")
        return False
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        print("=== Removing VIS System from Database ===\n")
        
        # 1. Drop VIS-related views
        print("1. Dropping VIS views...")
        cursor.execute("DROP VIEW IF EXISTS player_match_ratings_readable")
        cursor.execute("DROP VIEW IF EXISTS player_season_ratings_readable")
        print("   Dropped: player_match_ratings_readable, player_season_ratings_readable")
        
        # 2. Drop VIS-related tables
        print("2. Dropping VIS tables...")
        cursor.execute("DROP TABLE IF EXISTS player_match_ratings")
        cursor.execute("DROP TABLE IF EXISTS player_season_ratings")
        print("   Dropped: player_match_ratings, player_season_ratings")
        
        # 2b. Drop SPI and rotation_stats tables (also deprecated)
        print("2b. Dropping SPI and rotation_stats tables...")
        cursor.execute("DROP TABLE IF EXISTS player_spi_stats")
        cursor.execute("DROP TABLE IF EXISTS rotation_stats")
        print("   Dropped: player_spi_stats, rotation_stats")
        
        # 3. Remove vis_class and vis_weight columns from events
        # SQLite doesn't support DROP COLUMN directly before 3.35.0
        # We need to recreate the table without these columns
        print("3. Removing vis_class and vis_weight columns from events...")
        
        # Get current schema
        cursor.execute("PRAGMA table_info(events)")
        columns = cursor.fetchall()
        column_names = [col[1] for col in columns]
        
        if 'vis_class' not in column_names and 'vis_weight' not in column_names:
            print("   Columns already removed, skipping...")
        else:
            # Get columns to keep (all except vis_class and vis_weight)
            keep_columns = [col[1] for col in columns if col[1] not in ('vis_class', 'vis_weight')]
            columns_str = ', '.join(keep_columns)
            
            # Create new table without VIS columns
            cursor.execute(f"""
                CREATE TABLE events_new AS 
                SELECT {columns_str} FROM events
            """)
            
            # Drop old table
            cursor.execute("DROP TABLE events")
            
            # Rename new table
            cursor.execute("ALTER TABLE events_new RENAME TO events")
            
            # Recreate indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_match ON events(match_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_rally ON events(match_id, set_number, rally_number)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_events_external ON events(match_external_id)")
            
            print(f"   Removed columns, kept: {len(keep_columns)} columns")
        
        conn.commit()
        
        # 4. Verify
        print("\n4. Verifying...")
        cursor.execute("PRAGMA table_info(events)")
        new_columns = [col[1] for col in cursor.fetchall()]
        
        if 'vis_class' in new_columns or 'vis_weight' in new_columns:
            print("   ERROR: VIS columns still exist!")
            return False
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%rating%'")
        rating_tables = cursor.fetchall()
        if rating_tables:
            print(f"   ERROR: Rating tables still exist: {rating_tables}")
            return False
        
        print("   SUCCESS: VIS system completely removed")
        print(f"\n   Events table now has {len(new_columns)} columns:")
        for col in new_columns:
            print(f"     - {col}")
        
        return True
        
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    success = migrate()
    sys.exit(0 if success else 1)
