import sqlite3

DB_PATH = 'data/volley_fanatics.db'
MATCH_EXT_ID = 1104674

def check_distinct_descriptions():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get match ID
    cursor.execute("SELECT id FROM matches WHERE external_id = ?", (MATCH_EXT_ID,))
    match = cursor.fetchone()
    if not match:
        print("Match not found")
        return
    match_id = match['id']

    cursor.execute("""
        SELECT team_name, description, COUNT(*) as count
        FROM events 
        WHERE match_id = ? AND description LIKE '%Zdobywa punkt%'
        GROUP BY team_name, description
        ORDER BY team_name, description
    """, (match_id,))
    
    rows = cursor.fetchall()
    print(f"\nDistinct 'Zdobywa punkt' descriptions for Match {match_id}:")
    current_team = None
    for row in rows:
        if row['team_name'] != current_team:
            print(f"\n--- {row['team_name']} ---")
            current_team = row['team_name']
        print(f"{row['description']}: {row['count']}")

    conn.close()

if __name__ == "__main__":
    check_distinct_descriptions()
