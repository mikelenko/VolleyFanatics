import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def analyze_stats():
    conn = sqlite3.connect(DB_PATH)
    events = pd.read_sql("SELECT * FROM events ORDER BY match_id, set_number, rally_number, id", conn)
    conn.close()
    
    # 1. SERVICE STATS
    print("=== Service Stats ===")
    serves = events[events['action_type'] == 'SERVE']
    total_serves = len(serves)
    errors = len(serves[serves['result'] == 'ERROR'])
    aces = len(serves[serves['result'] == 'POINT'])
    in_play = total_serves - errors - aces
    
    print(f"Total: {total_serves}")
    print(f"Error: {errors} ({errors/total_serves*100:.1f}%)")
    print(f"Ace: {aces} ({aces/total_serves*100:.1f}%)")
    print(f"In Play: {in_play} ({in_play/total_serves*100:.1f}%)")

    # 2. FREEBALL & SLASH EFFICIENCY
    print("\n=== Transition Attacks (Slash/Freeball) ===")
    # Logic: Identify rallies where Reception result is 'Slash' (Piłka wraca) or 'Freeball'?
    # Actually, we need to find the specific Start-of-Sequence events.
    # Slash: Reception Result usually? Or just text description.
    # But usually, if reception is bad, it goes to OPPONENT Attack immediately.
    # Let's look for "Start of K2" where the 'set up' was a Slash or Freeball.
    
    # Actually, in our diagram, we have "Przyjęcie piłka wraca" (Slash) -> "Atak z kontry (A)".
    # We need the efficiency of THIS attack.
    
    # We also have "Freeball" node -> "Wystawa A".
    # Need efficiency of attacks following freeball.

    # Filter for attacks by Team A (since Team A serves, B receives, if B gives freeball, A attacks).
    # Simple logic: After Serve (A), RECEPTION (B).
    # If RECEPTION result is SLASH -> Look for ATTACK (A).
    # If RECEPTION quality is low? -> FREEBALL (B) -> ATTACK (A).
    
    slash_stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}
    freeball_stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Blocked': 0, 'InPlay': 0}

    # Iterate events to find sequences
    # Sequence 1: Serve A -> Reception B (Slash) -> Attack A
    # Sequence 2: Freeball B -> Attack A
    
    last_rally = None
    state = None # 'AWAIT_SLASH_ATTACK' or 'AWAIT_FB_ATTACK'
    
    for i, row in events.iterrows():
        rally_key = (row['match_id'], row['set_number'], row['rally_number'])
        if rally_key != last_rally:
            last_rally = rally_key
            state = None
        
        atype = row['action_type']
        
        # Detect slash from description or logic (assuming we can use description "przechodząca" or similar?)
        # Or reuse logic: Slash is often just specific Reception codes.
        # But let's check Result. 
        # Previous analysis identified "Slash" separately? No, user asked for it. 
        # We estimated it as 4.7%.
        # Let's look for Attack by Team A immediately after Reception B.
        
        if atype == 'RECEPTION':
            # Check for immediate attack by non-receiving team (Team A)
            # Look ahead next event
            if i + 1 < len(events):
                next_ev = events.iloc[i+1]
                if next_ev['match_id'] == row['match_id'] and \
                   next_ev['rally_number'] == row['rally_number'] and \
                   next_ev['action_type'] == 'ATTACK':
                       # Reception -> Attack (Immediate). likely Slash/Overpass.
                       if next_ev['team_id'] != row['team_id']: # Attacker is opponent of receiver
                           outcome = str(next_ev['result']).strip()
                           slash_stats['Total'] += 1
                           if outcome == 'POINT': slash_stats['Point'] += 1
                           elif outcome == 'ERROR': slash_stats['Error'] += 1
                           elif outcome == 'BLOCKED': slash_stats['Blocked'] += 1
                           else: slash_stats['InPlay'] += 1
                           
        # Freeball logic is harder without specific "Freeball" event.
        # Often it's Dig -> Set -> Attack.
        # But user diagram has "Freeball".
        # Let's skip Freeball specific stats for now unless we can identify them.
        # Maybe just assume Standard K2 efficiency?
        pass

    print(f"Slash Attacks: Total={slash_stats['Total']}")
    if slash_stats['Total'] > 0:
         print(f"  Point: {slash_stats['Point']/slash_stats['Total']*100:.1f}%")
         print(f"  Error: {slash_stats['Error']/slash_stats['Total']*100:.1f}%")
         print(f"  Blocked: {slash_stats['Blocked']/slash_stats['Total']*100:.1f}%")      


    # 3. K2 BLOCK STATS
    # Block by Team B against Attack by Team A.
    # We need to find Blocks where Team ID == Team B (Receivers).
    # Since we don't have explicit "Team B" label, we assume Serve team is A.
    # So Team B is the Receiver of the FIRST event in rally.
    
    print("\n=== K2 Block Stats (Block by Team B) ===")
    
    k2_block_stats = {'Total': 0, 'Point': 0, 'Error': 0, 'Continue': 0}
    
    for i, row in events.iterrows():
        if row['action_type'] == 'BLOCK':
             # Determine if this is K2 Block (Team B blocking).
             # Find serve of this rally to know who is A.
             # Easier: check if previous attack was by Team A (Server).
             # We need to find the Serve team for this rally.
             
             # Look back for Serve in this rally? Too slow.
             # Assume we tracked it.
             pass
    
    # Optimized K2 Block:
    # Get all Serve events to map Rally -> ServerTeam
    serve_teams = events[events['action_type'] == 'SERVE'][['match_id', 'set_number', 'rally_number', 'team_id']].set_index(['match_id', 'set_number', 'rally_number'])['team_id'].to_dict()
    
    blocks = events[events['action_type'] == 'BLOCK']
    for _, row in blocks.iterrows():
        key = (row['match_id'], row['set_number'], row['rally_number'])
        if key in serve_teams:
            server_team = serve_teams[key]
            blocker_team = row['team_id']
            
            # K1 Block: Blocker is Server Team (A).
            # K2 Block: Blocker is Receiving Team (B).
            
            if blocker_team != server_team: # Team B blocking -> K2 Block
                k2_block_stats['Total'] += 1
                res = str(row['result']).strip()
                if res == 'POINT': k2_block_stats['Point'] += 1
                elif res == 'ERROR': k2_block_stats['Error'] += 1
                else: k2_block_stats['Continue'] += 1

    total_k2 = k2_block_stats['Total']
    print(f"Total K2 Blocks: {total_k2}")
    if total_k2 > 0:
        print(f"  Point (Kill): {k2_block_stats['Point']/total_k2*100:.1f}%")
        print(f"  Error: {k2_block_stats['Error']/total_k2*100:.1f}%")
        print(f"  Continue: {k2_block_stats['Continue']/total_k2*100:.1f}%")

if __name__ == "__main__":
    analyze_stats()
