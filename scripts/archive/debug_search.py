import sys
import os
import sqlite3
import pandas as pd

# Add current dir to path to find sequence_webapp
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from sequence_webapp import SequenceFinder
import sequence_webapp
print(f"IMPORTED SEQUENCE_WEBAPP FROM: {sequence_webapp.__file__}")

# Mock payload as sent by frontend
steps = [
    {"action_type": "RECEPTION", "result": "Any", "team": "any"},
    {"action_type": "SET", "result": "None", "team": "same"},
    {"action_type": "ATTACK", "result": "None", "team": "same"}
]

print(f"Testing sequence: {steps}")

# Path relative to where we run the script (root of scratch)
db_path = os.path.join(current_dir, '..', 'data', 'volley_fanatics.db')
print(f"Using DB: {db_path}")

finder = SequenceFinder(db_path)

# 1. Manual inspection of a candidate rally
conn = sqlite3.connect(db_path)
# Find a rally with Reception -> Set -> Attack
# ensuring Set and Attack have NULL results just to be sure
query_seq = """
SELECT t1.match_id, t1.set_number, t1.rally_number
FROM events t1
JOIN events t2 ON t1.match_id=t2.match_id AND t1.set_number=t2.set_number AND t1.rally_number=t2.rally_number AND t2.id > t1.id
JOIN events t3 ON t1.match_id=t3.match_id AND t1.set_number=t3.set_number AND t1.rally_number=t3.rally_number AND t3.id > t2.id
WHERE t1.action_type='RECEPTION' 
  AND t2.action_type='SET'
  AND t3.action_type='ATTACK'
LIMIT 1
"""
df = pd.read_sql_query(query_seq, conn)
print("Candidate rally df:", df)
conn.close()

if not df.empty:
    m, s, r = df.iloc[0]['match_id'], df.iloc[0]['set_number'], df.iloc[0]['rally_number']
    print(f"Analyzing specific rally: {m}-{s}-{r}")
    
    # Filter events for this rally to manually debug
    rally_events = finder.events[
        (finder.events['match_id'] == m) & 
        (finder.events['set_number'] == s) & 
        (finder.events['rally_number'] == r)
    ].to_dict('records')
    
    # Limit to relevant events for clarity
    print("Events in rally:")
    relevant_indices = []
    for i, e in enumerate(rally_events):
        res_str = str(e['result']) if e['result'] is not None else 'None'
        print(f"  {i}: {e['action_type']} | Res: {e['result']} (str: {res_str}) | Team: {e['team_id']}")

    # Only run finder if we have data
    matches = finder.find_sequence(steps)
    print(f"Total matches found: {len(matches)}")
    
    # Check if this specific rally was found
    found = False
    for (rm, rs, rr), idx in matches:
        if (rm, rs, rr) == (m, s, r):
            found = True
            break
    print(f"Was candidate rally found? {found}")

else:
    print("No candidate rally found in DB structure??")
