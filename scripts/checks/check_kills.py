import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def check():
    conn = sqlite3.connect(DB_PATH)
    
    # 1. Total RECEPTION PERFECT
    q1 = "SELECT count(*) FROM events WHERE action_type='RECEPTION' AND result='PERFECT'"
    total_rec = pd.read_sql_query(q1, conn).iloc[0,0]
    
    # 2. RECEPTION PERFECT -> ... -> ATTACK POINT (First attack)
    # We need a bit more logic. Let's look for Attack Point in whole DB first.
    q2 = "SELECT count(*) FROM events WHERE action_type='ATTACK' AND result='POINT'"
    total_kills = pd.read_sql_query(q2, conn).iloc[0,0]
    
    print(f"Total RECEPTION PERFECT: {total_rec}")
    print(f"Total ATTACK POINT (All): {total_kills}")
    
    # 3. Join logic to see Rec Perfect -> Attack Point (Immediate)
    # This is rough, approximating immediate next actions
    # We'll select Rec Perf, and look at next 2 events for Attack Point
    
    df = pd.read_sql_query("SELECT match_id, set_number, rally_number, id, action_type, result, team_id FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    
    recs = df[(df['action_type']=='RECEPTION') & (df['result']=='PERFECT')].index
    
    kills_after_rec = 0
    errors_after_rec = 0
    none_after_rec = 0
    blocked_after_rec = 0
    
    for idx in recs:
        # scan next 3 events
        # usually Rec -> Set -> Attack
        found_attack = False
        for k in range(1, 4):
            if idx+k >= len(df): break
            ev = df.iloc[idx+k]
            # Verify same rally
            if ev['rally_number'] != df.iloc[idx]['rally_number']: break
            
            if ev['action_type'] == 'ATTACK':
                if ev['result'] == 'POINT': kills_after_rec += 1
                elif ev['result'] == 'ERROR': errors_after_rec += 1
                elif ev['result'] == 'BLOCKED': blocked_after_rec += 1
                elif ev['result'] is None: none_after_rec += 1 # Pandas might map None to None
                
                found_attack = True
                break # Count first attack only
        
    print(f"After RECEPTION PERFECT (First Attack):")
    print(f"  POINT: {kills_after_rec}")
    print(f"  ERROR: {errors_after_rec}")
    print(f"  BLOCKED: {blocked_after_rec}")
    print(f"  None (In Play): {none_after_rec}")

if __name__ == "__main__":
    check()
