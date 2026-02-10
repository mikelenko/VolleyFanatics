import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_k1_stats():
    conn = sqlite3.connect(DB_PATH)
    
    # 1. Fetch relevant events (Service, Reception, Set, Attack) ordered by sequence
    query = """
    SELECT id, match_id, set_number, rally_number, team_id, action_type, result, description
    FROM events
    WHERE action_type IN ('SERVE', 'RECEPTION', 'SET', 'ATTACK')
    ORDER BY match_id, set_number, rally_number, id
    """
    df = pd.read_sql(query, conn)
    conn.close()
    
    stats = {
        'NEGATIVE': {'Total': 0, 'Blocked': 0, 'Error': 0, 'Point': 0},
        '3M':       {'Total': 0, 'Blocked': 0, 'Error': 0, 'Point': 0},
        'POSITIVE': {'Total': 0, 'Blocked': 0, 'Error': 0, 'Point': 0},
        'PERFECT':  {'Total': 0, 'Blocked': 0, 'Error': 0, 'Point': 0}
    }
    
    current_reception = None
    
    # Iterate through events to find sequences: Reception -> ... -> Attack
    # We reset current_reception on new rally or Serve
    
    last_rally = None
    
    for _, row in df.iterrows():
        rally_key = (row['match_id'], row['set_number'], row['rally_number'])
        
        if rally_key != last_rally:
            current_reception = None
            last_rally = rally_key
            
        if row['action_type'] == 'SERVE':
            current_reception = None # Reset
            
        elif row['action_type'] == 'RECEPTION':
            # Classify Reception
            desc = str(row['description']) if row['description'] else ""
            res = str(row['result']) if row['result'] else ""
            
            if "3 metr" in desc:
                current_reception = '3M'
            elif res == 'NEGATIVE':
                current_reception = 'NEGATIVE'
            elif res == 'POSITIVE':
                current_reception = 'POSITIVE'
            elif res == 'PERFECT':
                current_reception = 'PERFECT'
            else:
                # Fallback for others (Slash/Error) - Ignore for attack stats usually?
                # Or map to Negative if we want strictness?
                # Let's keep it None if it's an Error (Ace) or Slash (returns immediately)
                current_reception = None
                
        elif row['action_type'] == 'ATTACK':
            if current_reception:
                # We found an attack following a classified reception in the same rally
                # Check outcome
                stats[current_reception]['Total'] += 1
                outcome = row['result']
                
                if outcome == 'BLOCKED':
                    stats[current_reception]['Blocked'] += 1
                elif outcome == 'ERROR':
                    stats[current_reception]['Error'] += 1
                elif outcome == 'POINT':
                    stats[current_reception]['Point'] += 1
                
                # Note: We only count the FIRST attack after reception usually (K1).
                # If there are multiple attacks in a rally, the later ones are K2/Transition.
                # However, this simple logic might count subsequent attacks if we don't clear `current_reception`.
                # FIX: Clear `current_reception` after processing the first attack to ensure we only measure K1 Sideout efficiency.
                current_reception = None 

    # Calculate Percentages
    print("=== K1 Attack Stats (Sideout) ===")
    results = {}
    for r_type, counts in stats.items():
        total = counts['Total']
        if total > 0:
            blk_pct = (counts['Blocked'] / total) * 100
            err_pct = (counts['Error'] / total) * 100
            pt_pct = (counts['Point'] / total) * 100
            print(f"{r_type}: Total={total}, Blocked={counts['Blocked']} ({blk_pct:.1f}%), Error={counts['Error']} ({err_pct:.1f}%), Point={counts['Point']} ({pt_pct:.1f}%)")
            results[r_type] = {'Blocked': blk_pct, 'Error': err_pct}
        else:
            print(f"{r_type}: No attacks found.")

if __name__ == "__main__":
    analyze_k1_stats()
