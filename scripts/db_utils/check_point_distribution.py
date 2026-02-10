import sqlite3

DB_PATH = 'data/volley_fanatics.db'
MATCH_EXT_ID = 1104674

def check_point_distribution():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print(f"Checking 'Zdobywa punkt' distribution for match external_id {MATCH_EXT_ID}...")
    
    # Get match ID first
    cursor.execute("SELECT id, home_team_id, away_team_id FROM matches WHERE external_id = ?", (MATCH_EXT_ID,))
    match = cursor.fetchone()
    
    if not match:
        print(f"Match with external_id {MATCH_EXT_ID} not found.")
        # Let's list available matches to see if we have it under a different ID or if it's missing
        cursor.execute("SELECT id, external_id FROM matches LIMIT 5")
        print("Available matches (first 5):")
        for m in cursor.fetchall():
            print(f"ID: {m['id']}, ExtID: {m['external_id']}")
        return

    match_id = match['id']
    print(f"Internal Match ID: {match_id}")

    # Count 'Zdobywa punkt' by team
    cursor.execute("""
        SELECT team_id, team_name, COUNT(*) as count
        FROM events 
        WHERE match_id = ? AND description LIKE '%Zdobywa punkt%'
        GROUP BY team_id
    """, (match_id,))
    
    rows = cursor.fetchall()
    print("\n'Zdobywa punkt' counts by team:")
    for row in rows:
        print(f"Team {row['team_name']} (ID: {row['team_id']}): {row['count']}")

    # Also check total events by team to see if one team is completely missing
    cursor.execute("""
        SELECT team_id, team_name, COUNT(*) as count
        FROM events 
        WHERE match_id = ?
        GROUP BY team_id
    """, (match_id,))
    
    print("\nTotal event counts by team:")
    for row in cursor.fetchall():
        print(f"Team {row['team_name']} (ID: {row['team_id']}): {row['count']}")

    conn.close()

if __name__ == "__main__":
    check_point_distribution()
