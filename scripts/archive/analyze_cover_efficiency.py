import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_cover_efficiency():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    # Stats for "Re-Attack" (Attack after Cover)
    stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}
    
    n_rows = len(events)
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        # Logic: 
        # 1. Identify "Cover": Attack (Team X) -> ... -> Touch (Team X) WITHOUT change of possession imply cover?
        # Actually, simpler: Attack (Team X) -> ... -> Attack (Team X) in same rally?
        # Yes, if Team X attacks, then attacks again, it implies they covered/dug the ball back.
        # But we specifically want "Cover" of a block, not just a long rally.
        # Usually Cover happens quickly. 
        # Let's look for: Attack (Team X) -> (Optional Block Team Y) -> Dig/Cover (Team X) -> Set (Team X) -> Attack (Team X).
        
        if row['action_type'] == 'ATTACK':
            team_x = row['team_id']
            
            # Check if this attack was "Covered". 
            # We used logic: outcome != Point/Error and Next Touch = Team X.
            
            outcome = str(row['result']).strip()
            is_covered = False
            
            if outcome not in ['POINT', 'ERROR'] and outcome != 'BLOCKED': # Blocked usually means Point for Opponent (Kill Block)
                # But sometimes Blocked is just a touch.
                # Actually, our DB 'BLOCKED' usually means Kill Block (Point).
                # So if it's In Play or unknown...
                
                # Look ahead for next touch
                for j in range(i+1, min(i+10, n_rows)):
                     ev = events.iloc[j]
                     if ev['match_id'] != row['match_id'] or ev['rally_number'] != row['rally_number']:
                         break # End of rally
                     
                     # Check who touches next
                     if ev['action_type'] in ['DIG', 'SET', 'ATTACK', 'FREEBALL', 'RECEPTION']:
                         if ev['team_id'] == team_x:
                             # Same team touched it -> Cover!
                             is_covered = True
                             
                             # NOW: Find the NEXT Attack by this team
                             # Continue searching from j
                             for k in range(j, min(j+10, n_rows)):
                                 ev2 = events.iloc[k]
                                 if ev2['match_id'] != row['match_id'] or ev2['rally_number'] != row['rally_number']:
                                     break
                                 
                                 if ev2['action_type'] == 'ATTACK' and ev2['team_id'] == team_x:
                                     # FOUND RE-ATTACK
                                     stats['Total'] += 1
                                     res = str(ev2['result']).strip()
                                     
                                     # Check for split point
                                     final_res = 'InPlay'
                                     if res == 'POINT': final_res = 'Point'
                                     elif res == 'ERROR': final_res = 'Error'
                                     elif res == 'BLOCKED': final_res = 'Blocked'
                                     else:
                                         # Lookahead for split point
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
                                     
                                     break # Found the re-attack, stop looking
                             break # Found the cover, stop looking for cover
                         else:
                             # Opponent touched it -> Defense (not Cover)
                             break
    
    print("=== Efficiency of Re-Attack (After Cover) ===")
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
    analyze_cover_efficiency()
