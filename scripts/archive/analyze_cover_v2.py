import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_cover_v2():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    stats = {
        'NEGATIVE': {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'Defense': 0, 'Cover': 0},
        '3M':       {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'Defense': 0, 'Cover': 0},
        'POSITIVE': {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'Defense': 0, 'Cover': 0},
        'PERFECT':  {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'Defense': 0, 'Cover': 0}
    }
    
    current_reception = None
    processed_rally = False
    n_rows = len(events)
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        # Reset rally
        if i > 0:
            prev = events.iloc[i-1]
            if (row['match_id'] != prev['match_id'] or 
                row['rally_number'] != prev['rally_number']):
                current_reception = None
                processed_rally = False
        
        atype = row['action_type']
        
        if atype == 'SERVE':
             current_reception = None
             processed_rally = False
             
        elif atype == 'RECEPTION':
            desc = str(row['description']) if row['description'] else ""
            res = str(row['result']) if row['result'] else ""
            if "3 metr" in desc: current_reception = '3M'
            elif res == 'NEGATIVE': current_reception = 'NEGATIVE'
            elif res == 'POSITIVE': current_reception = 'POSITIVE'
            elif res == 'PERFECT': current_reception = 'PERFECT'
            else: current_reception = None
        
        elif atype == 'ATTACK' and current_reception and not processed_rally:
            outcome = str(row['result']).strip()
            
            final_cat = 'Unknown'
            
            # Check for immediate result
            if outcome == 'POINT': final_cat = 'Point'
            elif outcome == 'ERROR': final_cat = 'Error'
            elif outcome == 'BLOCKED': final_cat = 'Blocked'
            else:
                # Lookahead
                has_next = False
                for j in range(i+1, min(i+5, n_rows)):
                     next_ev = events.iloc[j]
                     if next_ev['match_id'] != row['match_id'] or \
                        next_ev['rally_number'] != row['rally_number']:
                            break
                     
                     # 1. Check for Split Point (Attack Result)
                     if next_ev['action_type'] == 'ATTACK' and \
                        next_ev['team_id'] == row['team_id'] and \
                        str(next_ev['result']).strip() == 'POINT':
                            final_cat = 'Point'
                            has_next = True
                            break
                            
                     # 2. Check for Touches
                     # If next is BLOCK -> It's a block. Check result of block?
                     # Ideally we look for who touches the ball NEXT after the attack sequence.
                     if next_ev['action_type'] in ['DIG', 'SET', 'FREEBALL', 'RECEPTION']: 
                         if next_ev['team_id'] == row['team_id']:
                             final_cat = 'Cover'
                         else:
                             final_cat = 'Defense'
                         has_next = True
                         break
                     elif next_ev['action_type'] == 'BLOCK':
                         # If next is Block, check its result?
                         # Or check who touches AFTER Block?
                         # Usually Analysis focuses on Next Playable Touch.
                         pass
                
                if not has_next and final_cat == 'Unknown':
                    # If Attack has no result and no next event... assume Defense or Point?
                    # Most likely Defense if not marked.
                    final_cat = 'Defense'

            stats[current_reception]['Total'] += 1
            if final_cat in stats[current_reception]:
                stats[current_reception][final_cat] += 1
            
            processed_rally = True

    print("=== K1 Cover vs Defense Analysis (Fixed) ===")
    for r, c in stats.items():
        tot = c['Total']
        if tot > 0:
            print(f"{r}: Total={tot}")
            print(f"  Point: {c['Point']/tot*100:.1f}%")
            print(f"  Error: {c['Error']/tot*100:.1f}%")
            print(f"  Blocked: {c['Blocked']/tot*100:.1f}%")
            print(f"  Defense (Opp): {c['Defense']/tot*100:.1f}%")
            print(f"  Cover (Self): {c['Cover']/tot*100:.1f}%")
            
            continues = c['Defense'] + c['Cover']
            if continues > 0:
                print(f"  -> Of Continues: Cover={c['Cover']/continues*100:.1f}%, Def={c['Defense']/continues*100:.1f}%")

if __name__ == "__main__":
    analyze_cover_v2()
