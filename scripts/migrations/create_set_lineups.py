import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        print("Creating set_lineups table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS set_lineups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL,
                set_number INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                player_id INTEGER,
                position INTEGER,
                is_libero BOOLEAN DEFAULT 0,
                FOREIGN KEY (match_id) REFERENCES matches (id),
                FOREIGN KEY (team_id) REFERENCES teams (id),
                FOREIGN KEY (player_id) REFERENCES players (id)
            )
        """)
        
        # Add index for faster lookups
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_set_lineups_match_set ON set_lineups (match_id, set_number)")
        
        conn.commit()
        print("Table created successfully.")
        
    except Exception as e:
        print(f"Migration failed: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
