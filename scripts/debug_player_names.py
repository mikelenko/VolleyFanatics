"""
Debug script to find player name issues in the database.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 
                       "data", "volley_fanatics.db")

def debug_player_names():
    print(f"Using database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # Check events table for problematic names
    print("\n=== Events table ===")
    
    cur.execute("SELECT DISTINCT player_name FROM events WHERE player_name LIKE '%ebulj%'")
    print("Cebulj variants:", [r[0] for r in cur.fetchall()])
    
    cur.execute("SELECT DISTINCT player_name FROM events WHERE player_name LIKE '%Roho%'")
    print("Roho* variants:", [r[0] for r in cur.fetchall()])
    
    cur.execute("SELECT DISTINCT player_name FROM events WHERE player_name LIKE '%Krzysiek%'")
    print("Krzysiek variants:", [r[0] for r in cur.fetchall()])
    
    # Check players table
    print("\n=== Players table ===")
    
    cur.execute("SELECT DISTINCT name FROM players WHERE name LIKE '%ebulj%'")
    print("Cebulj variants:", [r[0] for r in cur.fetchall()])
    
    cur.execute("SELECT DISTINCT name FROM players WHERE name LIKE '%Roho%'")
    print("Roho* variants:", [r[0] for r in cur.fetchall()])
    
    cur.execute("SELECT DISTINCT name FROM players WHERE name LIKE '%Krzysiek%'")
    print("Krzysiek variants:", [r[0] for r in cur.fetchall()])
    
    # Check set_lineups table
    print("\n=== Set Lineups table ===")
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='set_lineups'")
    if cur.fetchone():
        # Check structure first
        cur.execute("PRAGMA table_info(set_lineups)")
        cols = [r[1] for r in cur.fetchall()]
        print(f"Columns in set_lineups: {cols}")
        
        # Find player name columns
        player_cols = [c for c in cols if 'player' in c.lower() or 'p1' in c.lower()]
        print(f"Player columns: {player_cols}")
    else:
        print("set_lineups table not found")
    
    # List all tables
    print("\n=== All tables ===")
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    print("Tables:", [r[0] for r in cur.fetchall()])
    
    conn.close()

if __name__ == "__main__":
    debug_player_names()
