import sqlite3
import pandas as pd

conn = sqlite3.connect('data/volley_fanatics.db')

# Load events sorted
events_df = pd.read_sql("""
    SELECT id, match_id, set_number, rally_number, team_id, action_type, result, vis_class
    FROM events
    ORDER BY match_id, set_number, rally_number, id
""", conn)

# Build opponent map
matches = pd.read_sql("SELECT id, home_team_id, away_team_id FROM matches", conn)
opp_map = {}
for _, m in matches.iterrows():
    opp_map[(m['id'], m['home_team_id'])] = m['away_team_id']
    opp_map[(m['id'], m['away_team_id'])] = m['home_team_id']

# Analyze defended attacks
defended_attacks = events_df[events_df['vis_class'] == 'ATTACK_DEFENDED'].copy()

print("Scanning for counter-attacks...")
found_others = 0
found_points = 0

for _, atk in defended_attacks.iterrows():
    # Find opponent
    opponent = opp_map.get((atk['match_id'], atk['team_id']))
    if not opponent: continue
    
    # Get future events
    future = events_df[
        (events_df['match_id'] == atk['match_id']) &
        (events_df['set_number'] == atk['set_number']) &
        (events_df['rally_number'] == atk['rally_number']) &
        (events_df['id'] > atk['id'])
    ]
    
    # Find next attack
    next_atks = future[future['action_type'] == 'ATTACK']
    if next_atks.empty: continue
    
    cnt_atk = next_atks.iloc[0]
    
    if cnt_atk['team_id'] == opponent:
        vis = str(cnt_atk['vis_class'])
        res = str(cnt_atk['result'])
        
        if 'POINT' in vis:
            found_points += 1
        elif 'ERROR' not in vis and 'BLOCKED' not in vis and 'DEFENDED' not in vis:
            found_others += 1
            if found_others <= 10:
                print(f"K2_OTHER Found! ID: {cnt_atk['id']}")
                print(f"  Vis: '{cnt_atk['vis_class']}' ({type(cnt_atk['vis_class'])})")
                print(f"  Result: '{cnt_atk['result']}'")
                print(f"  Team: {cnt_atk['team_id']} (Expected Opponent: {opponent})")
                print("---")

print(f"\nTotal Points found: {found_points}")
print(f"Total Others found: {found_others}")

conn.close()
