import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def reset_events_table():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Dropping events table...")
    cursor.execute("DROP TABLE IF EXISTS events")
    
    print("Recreating events table...")
    create_stmt = """
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER,
        external_id TEXT UNIQUE,
        set_number INTEGER,
        player_id INTEGER,
        player_name TEXT,
        player_in_id INTEGER,
        player_in_name TEXT,
        player_out_id INTEGER,
        player_out_name TEXT,
        team_id INTEGER,
        team_name TEXT,
        action_type TEXT,
        result TEXT,
        score_home_at_time INTEGER,
        score_away_at_time INTEGER,
        description TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE,
        FOREIGN KEY(player_id) REFERENCES players(id),
        FOREIGN KEY(player_in_id) REFERENCES players(id),
        FOREIGN KEY(player_out_id) REFERENCES players(id),
        FOREIGN KEY(team_id) REFERENCES teams(id)
    );
    """
    cursor.execute(create_stmt)
    
    conn.commit()
    conn.close()
    print("Events table reset successfully (with player_in columns).")

if __name__ == "__main__":
    reset_events_table()
