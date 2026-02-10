import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_stats_v2():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    # 1. SERVICE STATS
    print("=== Service Stats ===")
    serves = events[events['action_type'] == 'SERVE']
    total_serves = len(serves)
    errors = len(serves[serves['result'] == 'ERROR'])
    # "Zdobywa punkt" serve is Ace? Let's check descriptions or result='POINT'
    # From previous check: 717 SERVE POINT.
    aces = len(serves[serves['result'] == 'POINT'])
    in_play = total_serves - errors - aces
    
    print(f"Total: {total_serves}")
    print(f"Error: {errors} ({errors/total_serves*100:.1f}%)")
    print(f"Ace: {aces} ({aces/total_serves*100:.1f}%)")
    print(f"In Play: {in_play} ({in_play/total_serves*100:.1f}%)")

    # 2. SLASH (Piłka wraca) EFFICIENCY
    print("\n=== Slash/Overpass Attacks ===")
    
    slash_stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}
    
    # Iterate to find Reception 'Przyjecie pilka wraca' -> Immediate Attack
    
    n_rows = len(events)
    
    for i in range(n_rows):
        row = events.iloc[i]
        
        if row['action_type'] == 'RECEPTION' and row['description'] == 'Przyjecie pilka wraca':
            # Look ahead for immediate attack by OPPONENT (Team A usually)
            # Actually, check next event in same rally
            if i + 1 < n_rows:
                next_ev = events.iloc[i+1]
                if next_ev['match_id'] == row['match_id'] and \
                   next_ev['rally_number'] == row['rally_number']:
                       
                       # It should be an attack
                       if next_ev['action_type'] == 'ATTACK':
                           # Is it a slash attack?
                           # Yes, if reception is overpass, next touch is attack.
                           
                           # Check Outcome
                           # Note: Attack might be split into "Atak" then "Zdobywa punkt - Atak" (Point)
                           # Lookahead for point logic again
                           
                           outcome = str(next_ev['result']).strip()
                           final_outcome = 'InPlay'
                           
                           if outcome == 'POINT': final_outcome = 'Point'
                           elif outcome == 'ERROR': final_outcome = 'Error'
                           elif outcome == 'BLOCKED': final_outcome = 'Blocked'
                           elif outcome == 'None':
                               # Check next next event for Point
                               if i + 2 < n_rows:
                                   ev2 = events.iloc[i+2]
                                   if ev2['match_id'] == row['match_id'] and \
                                      ev2['rally_number'] == row['rally_number'] and \
                                      ev2['action_type'] == 'ATTACK' and \
                                      ev2['result'] == 'POINT':
                                       final_outcome = 'Point'

                           slash_stats['Total'] += 1
                           if final_outcome == 'Point': slash_stats['Point'] += 1
                           elif final_outcome == 'Error': slash_stats['Error'] += 1
                           elif final_outcome == 'Blocked': slash_stats['Blocked'] += 1
                           else: slash_stats['InPlay'] += 1

    print(f"Slash Attacks: Total={slash_stats['Total']}")
    if slash_stats['Total'] > 0:
         print(f"  Point: {slash_stats['Point']/slash_stats['Total']*100:.1f}%")
         print(f"  Error: {slash_stats['Error']/slash_stats['Total']*100:.1f}%")
         print(f"  Blocked: {slash_stats['Blocked']/slash_stats['Total']*100:.1f}%")      
         print(f"  InPlay: {slash_stats['InPlay']/slash_stats['Total']*100:.1f}%")

if __name__ == "__main__":
    analyze_stats_v2()
