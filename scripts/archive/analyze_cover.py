import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_cover():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    # Stats buckets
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
        
        # New rally reset
        if i > 0:
            prev = events.iloc[i-1]
            if (row['match_id'] != prev['match_id'] or 
                row['set_number'] != prev['set_number'] or 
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
        
        elif atype == 'ATTACK' and current_reception and not processed_rally:
            # Found K1 Attack
            outcome = str(row['result']).strip()
            
            # Determine Final Outcome
            final_cat = 'Unknown'
            
            if outcome == 'POINT':
                final_cat = 'Point'
            elif outcome == 'ERROR':
                final_cat = 'Error'
            elif outcome == 'BLOCKED':
                final_cat = 'Blocked'
            else:
                # In Play - Check next event team
                # Look ahead
                has_next = False
                for j in range(i+1, min(i+5, n_rows)): # Look ahead a few events
                     next_ev = events.iloc[j]
                     if next_ev['match_id'] != row['match_id'] or \
                        next_ev['rally_number'] != row['rally_number']:
                            break # End of rally
                     
                     if next_ev['action_type'] in ['DIG', 'SET', 'ATTACK', 'FREEBALL']:
                         # Found next touch
                         if next_ev['team_id'] == row['team_id']:
                             final_cat = 'Cover' # Same team touches ball -> Cover/Rebound
                         else:
                             final_cat = 'Defense' # Opponent touches ball -> Defense
                         has_next = True
                         break
                
                if not has_next:
                    # Rally ended without Point/Error recorded on Attack? 
                    # Maybe Error on next touch? Or data missing.
                    # Assume Defense (Opponent ball) if unclear, or ignore?
                    # Let's count as Defense default?
                    final_cat = 'Defense'

            stats[current_reception]['Total'] += 1
            if final_cat in stats[current_reception]:
                stats[current_reception][final_cat] += 1
            
            processed_rally = True # Only count first attack of K1

    print("=== K1 Cover vs Defense Analysis ===")
    for r, c in stats.items():
        tot = c['Total']
        if tot > 0:
            def_pct = c['Defense'] / tot * 100
            cov_pct = c['Cover'] / tot * 100
            blk_pct = c['Blocked'] / tot * 100 # Kill Block
            # Note: Blocked here is Kill Block. 
            # Cover often happens OFF the block. 
            # So "Total Block Touches" = Blocked(Kill) + Cover? 
            # Not necessarily, Cover can be from net rebound or dig.
            # But usually Cover implies Block Touch.
            
            print(f"{r}: Total={tot}")
            print(f"  Point: {c['Point']/tot*100:.1f}%")
            print(f"  Error: {c['Error']/tot*100:.1f}%")
            print(f"  Kill Block: {blk_pct:.1f}%")
            print(f"  Defense (Opp): {def_pct:.1f}%")
            print(f"  Cover (Self): {cov_pct:.1f}%")
            
            # Ratio of "Continues"
            continues = c['Defense'] + c['Cover']
            if continues > 0:
                print(f"  -> Of Continues: Cover={c['Cover']/continues*100:.1f}%, Def={c['Defense']/continues*100:.1f}%")

if __name__ == "__main__":
    analyze_cover()
