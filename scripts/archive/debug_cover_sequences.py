import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def debug_cover_sequences():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    count_point = 0
    count_error = 0
    
    n_rows = len(events)
    
    print("=== Debugging Re-Attack Sequences ===")
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        if row['action_type'] == 'ATTACK':
            team_x = row['team_id']
            outcome = str(row['result']).strip()
            
            if outcome not in ['POINT', 'ERROR', 'BLOCKED']:
                # Potential Cover
                 for j in range(i+1, min(i+10, n_rows)):
                     ev = events.iloc[j]
                     if ev['match_id'] != row['match_id'] or ev['rally_number'] != row['rally_number']:
                         break 
                     
                     if ev['action_type'] in ['DIG', 'SET', 'ATTACK', 'FREEBALL', 'RECEPTION']:
                         if ev['team_id'] == team_x: # Cover!
                             
                             # Find Re-Attack
                             for k in range(j, min(j+10, n_rows)):
                                 ev2 = events.iloc[k]
                                 if ev2['match_id'] != row['match_id'] or ev2['rally_number'] != row['rally_number']:
                                     break
                                 
                                 if ev2['action_type'] == 'ATTACK' and ev2['team_id'] == team_x:
                                     # FOUND RE-ATTACK
                                     res = str(ev2['result']).strip()
                                     
                                     if res == 'POINT':
                                         if count_point < 3:
                                             print(f"\n[POINT SEQ] Match {row['match_id']} Set {row['set_number']} Rally {row['rally_number']}")
                                             print(f"  1. Original Attack: {row['id']} {row['action_type']} {row['result']}")
                                             print(f"  2. Intermediate: {ev['id']} {ev['action_type']} (Team {ev['team_id']})")
                                             print(f"  3. Re-Attack: {ev2['id']} {ev2['action_type']} {ev2['result']}")
                                             count_point += 1
                                     else:
                                         if count_error < 3:
                                             print(f"\n[OTHER SEQ] Match {row['match_id']} Set {row['set_number']} Rally {row['rally_number']}")
                                             print(f"  1. Original Attack: {row['id']} {row['action_type']} {row['result']}")
                                             print(f"  2. Intermediate: {ev['id']} {ev['action_type']} (Team {ev['team_id']})")
                                             print(f"  3. Re-Attack: {ev2['id']} {ev2['action_type']} {ev2['result']}")
                                             count_error += 1
                                     
                                     break 
                             break
                         else:
                             break
        
        if count_point >= 3 and count_error >= 3:
            break

if __name__ == "__main__":
    debug_cover_sequences()
