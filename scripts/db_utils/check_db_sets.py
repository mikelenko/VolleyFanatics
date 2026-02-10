import sqlite3
import os
import sys

# Adjust path to find the database
# Assuming we run this from scratch/scripts/db_utils or similar, but let's use absolute path logic or relative to root
# The DB is at data/volley_fanatics.db relative to the project root (scratch)

current_dir = os.path.dirname(os.path.abspath(__file__))
# Go up 2 levels to reach 'scratch' from 'scratch/scripts/db_utils'
project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
# Actually, let's just look for 'data' folder.
# If we are in c:\Users\micha\.gemini\antigravity\scratch\scripts\db_utils
# root is c:\Users\micha\.gemini\antigravity\scratch

db_path = os.path.join(os.path.dirname(os.path.dirname(current_dir)), 'data', 'volley_fanatics.db')

if not os.path.exists(db_path):
    # Try alternative path if running from root
    db_path = 'data/volley_fanatics.db'

print(f"Checking database at: {db_path}")

if not os.path.exists(db_path):
    print("Database file not found!")
    sys.exit(1)

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    query = """
    SELECT 
        m.match_id,
        t1.name as home_team, 
        t2.name as away_team,
        e.set_number, 
        COUNT(e.event_id) as event_count
    FROM events e
    JOIN matches m ON e.match_id = m.match_id
    JOIN teams t1 ON m.home_team_id = t1.team_id
    JOIN teams t2 ON m.away_team_id = t2.team_id
    GROUP BY m.match_id, e.set_number
    ORDER BY m.match_id DESC, e.set_number ASC
    """

    cursor.execute(query)
    rows = cursor.fetchall()

    if not rows:
        print("No events found in the database.")
    else:
        print(f"{'Match ID':<10} | {'Home Team':<30} | {'Away Team':<30} | {'Set':<5} | {'Events':<10}")
        print("-" * 100)
        for row in rows:
            match_id, home, away, set_num, count = row
            print(f"{match_id:<10} | {home:<30} | {away:<30} | {set_num:<5} | {count:<10}")

except sqlite3.Error as e:
    print(f"Database error: {e}")
finally:
    if conn:
        conn.close()
