import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_k1_stats():
    conn = sqlite3.connect(DB_PATH)
    
    # 1. Fetch relevant events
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
    last_rally = None
    
    for _, row in df.iterrows():
        rally_key = (row['match_id'], row['set_number'], row['rally_number'])
        
        if rally_key != last_rally:
            current_reception = None
            last_rally = rally_key
            
        if row['action_type'] == 'SERVE':
            current_reception = None 
            
        elif row['action_type'] == 'RECEPTION':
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
                current_reception = None
                
        elif row['action_type'] == 'ATTACK':
            if current_reception:
                outcome = str(row['result']).strip() # Strip whitespace!
                
                stats[current_reception]['Total'] += 1
                
                if outcome == 'BLOCKED':
                    stats[current_reception]['Blocked'] += 1
                elif outcome == 'ERROR':
                    stats[current_reception]['Error'] += 1
                elif outcome == 'POINT':
                    stats[current_reception]['Point'] += 1
                
                # Only count the first attack
                current_reception = None 

    print("=== K1 Attack Stats (Sideout) ===")
    for r_type, counts in stats.items():
        total = counts['Total']
        if total > 0:
            blk_pct = (counts['Blocked'] / total) * 100
            err_pct = (counts['Error'] / total) * 100
            pt_pct = (counts['Point'] / total) * 100
            print(f"{r_type}: Total={total}, Blocked={blk_pct:.1f}%, Error={err_pct:.1f}%, Point={pt_pct:.1f}%")
        else:
            print(f"{r_type}: No attacks found.")

if __name__ == "__main__":
    analyze_k1_stats()
