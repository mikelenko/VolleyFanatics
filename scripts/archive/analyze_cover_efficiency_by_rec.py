import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_cover_efficiency_by_rec():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    # Stats buckets
    stats = {
        'NEGATIVE': {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0},
        '3M':       {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0},
        'POSITIVE': {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0},
        'PERFECT':  {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}
    }
    
    current_reception = None
    n_rows = len(events)
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        # Reset rally context
        if i > 0:
            prev = events.iloc[i-1]
            if (row['match_id'] != prev['match_id'] or 
                row['rally_number'] != prev['rally_number']):
                current_reception = None
        
        atype = row['action_type']
        
        if atype == 'SERVE':
             current_reception = None
             
        elif atype == 'RECEPTION':
            desc = str(row['description']) if row['description'] else ""
            res = str(row['result']) if row['result'] else ""
            if "3 metr" in desc: current_reception = '3M'
            elif res == 'NEGATIVE': current_reception = 'NEGATIVE'
            elif res == 'POSITIVE': current_reception = 'POSITIVE'
            elif res == 'PERFECT': current_reception = 'PERFECT'
            else: current_reception = None
        
        elif atype == 'ATTACK' and current_reception:
            team_x = row['team_id']
            outcome = str(row['result']).strip()
            
            # Check for Cover logic (Same as v3 fix)
            
            # Skip split rows
            if i+1 < n_rows:
                ev_next = events.iloc[i+1]
                if ev_next['match_id'] == row['match_id'] and \
                   ev_next['rally_number'] == row['rally_number'] and \
                   ev_next['action_type'] == 'ATTACK' and \
                   ev_next['team_id'] == team_x:
                    continue 

            if outcome not in ['POINT', 'ERROR'] and outcome != 'BLOCKED': 
                # Potential Cover
                for j in range(i+1, min(i+10, n_rows)):
                     ev = events.iloc[j]
                     if ev['match_id'] != row['match_id'] or ev['rally_number'] != row['rally_number']:
                         break 
                     
                     if ev['action_type'] == 'DIG' and ev['team_id'] == team_x:
                         # Found Cover Dig
                         
                         # Find Re-Attack
                         for k in range(j+1, min(j+10, n_rows)):
                             ev2 = events.iloc[k]
                             if ev2['match_id'] != row['match_id'] or ev2['rally_number'] != row['rally_number']:
                                 break
                             
                             if ev2['action_type'] == 'ATTACK' and ev2['team_id'] == team_x:
                                 # FOUND RE-ATTACK
                                 stats[current_reception]['Total'] += 1
                                 res = str(ev2['result']).strip()
                                 
                                 final_res = 'InPlay'
                                 if res == 'POINT': final_res = 'Point'
                                 elif res == 'ERROR': final_res = 'Error'
                                 elif res == 'BLOCKED': final_res = 'Blocked'
                                 else:
                                      if k+1 < n_rows:
                                          ev3 = events.iloc[k+1]
                                          if ev3['match_id'] == row['match_id'] and \
                                             ev3['rally_number'] == row['rally_number'] and \
                                             ev3['action_type'] == 'ATTACK' and \
                                             ev3['result'] == 'POINT':
                                              final_res = 'Point'

                                 if final_res == 'Point': stats[current_reception]['Point'] += 1
                                 elif final_res == 'Error': stats[current_reception]['Error'] += 1
                                 elif final_res == 'Blocked': stats[current_reception]['Blocked'] += 1
                                 else: stats[current_reception]['InPlay'] += 1
                                 
                                 break 
                         break 
                     elif ev['action_type'] in ['SET', 'ATTACK', 'FREEBALL'] and ev['team_id'] != team_x:
                         break

    print("=== Re-Attack Efficiency by Reception Quality ===")
    for r, c in stats.items():
        tot = c['Total']
        if tot > 0:
            print(f"{r}: Total={tot}")
            print(f"  Point: {c['Point']/tot*100:.1f}%")
            print(f"  Error: {c['Error']/tot*100:.1f}%")
            print(f"  Blocked: {c['Blocked']/tot*100:.1f}%")
            print(f"  In Play: {c['InPlay']/tot*100:.1f}%")
        else:
             print(f"{r}: No samples.")

if __name__ == "__main__":
    analyze_cover_efficiency_by_rec()
