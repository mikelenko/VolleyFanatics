import sqlite3
import os
import sys
import io

# Force UTF-8 encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'volley_fanatics.db')

def debug_names():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        print("Sampling events with '.' in name (orphaned or unmatched):")
        # Check events where name has '.' AND (player_id is NULL OR player_id NOT IN players)
        # For simplicity, just check name has '.'
        cursor.execute("SELECT id, player_id, player_name, team_id FROM events WHERE player_name LIKE '%.%' LIMIT 10")
        rows = cursor.fetchall()
        
        for row in rows:
            print(f"\nEvent ID: {row['id']}, Team ID: {row['team_id']}, Name: '{row['player_name']}'")
            
            # Check if player_id is valid
            if row['player_id']:
                cursor.execute("SELECT name FROM players WHERE id = ?", (row['player_id'],))
                player = cursor.fetchone()
                if player:
                    print(f"  -> ID {row['player_id']} VALID: '{player['name']}' (Why is name still short?)")
                else:
                    print(f"  -> ID {row['player_id']} ORPHANED (Not in players table)")
            else:
                print("  -> ID is NULL")

            # Try to find potential matches in players table by last name
            try:
                parts = row['player_name'].split('.')
                last = parts[-1].strip()
                print(f"  -> Searching for players with last name '{last}' in team {row['team_id']}...")
                cursor.execute("SELECT id, name, team_id FROM players WHERE name LIKE ? AND team_id = ?", (f"%{last}%", row['team_id']))
                matches = cursor.fetchall()
                if matches:
                    for m in matches:
                        print(f"     Found candidate: {m['name']} (ID: {m['id']})")
                else:
                    print("     NO MATCHES found in team.")
                    # Check other teams
                    cursor.execute("SELECT id, name, team_id FROM players WHERE name LIKE ?", (f"%{last}%",))
                    matches_all = cursor.fetchall()
                    if matches_all:
                        print(f"     Found {len(matches_all)} candidates in OTHER teams.")
                    else:
                        print("     NO MATCHES found in DB.")

            except Exception as e:
                print(f"  Parsing error: {e}")

    except Exception as e:
        print(f"Debug failed: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    debug_names()
