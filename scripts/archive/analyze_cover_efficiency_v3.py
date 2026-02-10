import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_cover_efficiency_v3():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}
    
    n_rows = len(events)
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        if row['action_type'] == 'ATTACK':
            team_x = row['team_id']
            outcome = str(row['result']).strip()
            
            # Skip Kill Blocks and Direct Errors
            if outcome not in ['POINT', 'ERROR'] and outcome != 'BLOCKED': 
                
                # Check for "Split Row" first:
                # If next event is ATTACK by same team with result, it's the SAME ATTACK, not a cover.
                is_split_row = False
                if i+1 < n_rows:
                    ev_next = events.iloc[i+1]
                    if ev_next['match_id'] == row['match_id'] and \
                       ev_next['rally_number'] == row['rally_number'] and \
                       ev_next['action_type'] == 'ATTACK' and \
                       ev_next['team_id'] == team_x:
                        is_split_row = True
                
                if is_split_row:
                    continue # Skip this row, we will handle the outcome on the next row or it's just a split
                
                # Now look for Cover
                for j in range(i+1, min(i+10, n_rows)):
                     ev = events.iloc[j]
                     if ev['match_id'] != row['match_id'] or ev['rally_number'] != row['rally_number']:
                         break 
                     
                     # Key fix: A Cover touch must be a DIG (or maybe Block/Set). 
                     # It cannot be ATTACK (that would be the split row or the next attack).
                     # Wait, can you have Attack -> Attack? No, you need a set usually.
                     # So if next touch is DIG by Team X, it's cover.
                     
                     if ev['action_type'] == 'DIG' and ev['team_id'] == team_x:
                         # Found Cover Dig!
                         
                         # Now search for the subsequent Re-Attack
                         for k in range(j+1, min(j+10, n_rows)):
                             ev2 = events.iloc[k]
                             if ev2['match_id'] != row['match_id'] or ev2['rally_number'] != row['rally_number']:
                                 break
                             
                             if ev2['action_type'] == 'ATTACK' and ev2['team_id'] == team_x:
                                 # FOUND RE-ATTACK
                                 stats['Total'] += 1
                                 res = str(ev2['result']).strip()
                                 
                                 # Handle Split Point for Re-Attack too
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

                                 if final_res == 'Point': stats['Point'] += 1
                                 elif final_res == 'Error': stats['Error'] += 1
                                 elif final_res == 'Blocked': stats['Blocked'] += 1
                                 else: stats['InPlay'] += 1
                                 
                                 break 
                         break 
                     
                     elif ev['action_type'] in ['SET', 'ATTACK', 'FREEBALL'] and ev['team_id'] != team_x:
                         # Opponent touch -> Defense
                         break

    print("=== Efficiency of Re-Attack (Fixed) ===")
    tot = stats['Total']
    if tot > 0:
        print(f"Total Re-Attacks found: {tot}")
        print(f"  Point: {stats['Point']} ({stats['Point']/tot*100:.1f}%)")
        print(f"  Error: {stats['Error']} ({stats['Error']/tot*100:.1f}%)")
        print(f"  Blocked (Kill): {stats['Blocked']} ({stats['Blocked']/tot*100:.1f}%)")
        print(f"  In Play: {stats['InPlay']} ({stats['InPlay']/tot*100:.1f}%)")
    else:
        print("No Re-Attacks found matching criteria.")

if __name__ == "__main__":
    analyze_cover_efficiency_v3()
