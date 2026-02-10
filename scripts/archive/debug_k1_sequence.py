import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def inspect_rallies():
    conn = sqlite3.connect(DB_PATH)
    
    # Find 3 match_id/rally_number pairs that have a POINT attack
    query_rally = """
    SELECT match_id, set_number, rally_number 
    FROM events 
    WHERE action_type='ATTACK' AND result='POINT' 
    LIMIT 3
    """
    rallies = pd.read_sql(query_rally, conn)
    
    for _, r in rallies.iterrows():
        print(f"\n--- Inspecting Rally: {r['match_id']} Set {r['set_number']} Rally {r['rally_number']} ---")
        
        # Get all events for this rally
        q = f"""
        SELECT id, team_id, action_type, result, description 
        FROM events 
        WHERE match_id='{r['match_id']}' AND set_number={r['set_number']} AND rally_number={r['rally_number']}
        ORDER BY id
        """
        events = pd.read_sql(q, conn)
        print(events)

    conn.close()

if __name__ == "__main__":
    inspect_rallies()
