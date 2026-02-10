import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def recreate_events_table():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Dropping old events table...")
    cursor.execute("DROP TABLE IF EXISTS events")
    
    print("Creating new events table...")
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id INTEGER,
        match_external_id TEXT,
        set_number INTEGER,
        rally_number INTEGER,            -- Rally number in set (1, 2, 3...)
        event_number_in_rally INTEGER,   -- Event number in rally (1, 2, 3...)
        event_number_in_set INTEGER,     -- Global event number in set (1, 2, 3...)
        player_id INTEGER,       -- Active player (generic)
        player_name TEXT,
        player_in_id INTEGER,    -- Explicit Player IN (for substitutions)
        player_in_name TEXT,
        player_out_id INTEGER,   -- Player OUT (for substitutions)
        player_out_name TEXT,
        team_id INTEGER,
        team_name TEXT,
        action_type TEXT, -- 'ATTACK', 'BLOCK', etc.
        result TEXT, -- 'POINT', 'ERROR', etc.
        score_home_at_time INTEGER,
        score_away_at_time INTEGER,
        description TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE,
        FOREIGN KEY(player_id) REFERENCES players(id),
        FOREIGN KEY(team_id) REFERENCES teams(id)
    );
    """)
    
    conn.commit()
    conn.close()
    print("Events table recreated successfully.")

if __name__ == "__main__":
    recreate_events_table()
