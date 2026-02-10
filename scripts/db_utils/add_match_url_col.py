import sqlite3
import os

# Adjust path to find the database
# Assuming we run this from scratch/scripts/db_utils or similar, but let's use absolute path logic or relative to root
# The DB is at data/volley_fanatics.db relative to the project root (scratch)

current_dir = os.path.dirname(os.path.abspath(__file__))
# Go up 2 levels to reach 'scratch' from 'scratch/scripts/db_utils'
# Actually, let's just look for 'data' folder.
# If we are in c:\Users\micha\.gemini\antigravity\scratch\scripts\db_utils
# root is c:\Users\micha\.gemini\antigravity\scratch

db_path = os.path.join(os.path.dirname(os.path.dirname(current_dir)), 'data', 'volley_fanatics.db')

if not os.path.exists(db_path):
    # Try alternative path if running from root
    db_path = 'data/volley_fanatics.db'

print(f"Migrating database at: {db_path}")

if not os.path.exists(db_path):
    print("Database file not found!")
    exit(1)

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check if column exists
    cursor.execute("PRAGMA table_info(matches)")
    columns = [col[1] for col in cursor.fetchall()]
    
    if 'match_url' not in columns:
        print("Adding 'match_url' column to 'matches' table...")
        cursor.execute("ALTER TABLE matches ADD COLUMN match_url TEXT")
        conn.commit()
        print("Migration successful.")
    else:
        print("'match_url' column already exists.")

except sqlite3.Error as e:
    print(f"Database error: {e}")
finally:
    if conn:
        conn.close()
