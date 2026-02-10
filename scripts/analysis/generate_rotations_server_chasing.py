"""
Generate simple_rotations using server-chasing algorithm.
Saves rotations_needed for each rally.
"""

import sqlite3
import sys
import os

DB_PATH = 'data/volley_fanatics.db'

def rotate_lineup(lineup):
    """Rotate lineup clockwise."""
    return {
        1: lineup[2], 2: lineup[3], 3: lineup[4],
        4: lineup[5], 5: lineup[6], 6: lineup[1]
    }

def find_player_position(lineup, player_id):
    """Find which position a player is at."""
    for pos, pid in lineup.items():
        if pid == player_id:
            return pos
    return None

def get_starting_lineups(conn, match_id, set_number):
    """Get starting lineups for both teams."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT team_id, position, player_id
        FROM set_lineups
        WHERE match_id = ? AND set_number = ?
        ORDER BY team_id, position
    """, (match_id, set_number))
    
    lineups = {}
    for row in cursor.fetchall():
        team_id = row['team_id']
        if team_id not in lineups:
            lineups[team_id] = {}
        lineups[team_id][row['position']] = row['player_id']
    
    return lineups

def process_set_server_chasing(conn, match_id, set_number, home_team_id, away_team_id, verbose=False):
    """Process set using server-chasing algorithm and save to simple_rotations."""
    
    lineups = get_starting_lineups(conn, match_id, set_number)
    if not lineups:
        return []
    
    cursor = conn.cursor()
    
    # Get season and match_url_id (real external_id)
    cursor.execute("SELECT season, match_url_id FROM matches WHERE match_id = ?", (match_id,))
    match_row = cursor.fetchone()
    match_external_id = match_row['match_url_id'] if match_row and match_row['match_url_id'] else None
    season = match_row['season'] if match_row else None
    
    # Get team names
    cursor.execute("SELECT team_id, name FROM teams WHERE team_id IN (?, ?)", (home_team_id, away_team_id))
    team_names = {row['team_id']: row['name'] for row in cursor.fetchall()}
    
    cursor.execute("""
        SELECT * FROM events
        WHERE match_id = ? AND set_number = ?
        ORDER BY event_number_in_set
    """, (match_id, set_number))
    
    events = cursor.fetchall()
    
    # Find SERVE events
    serve_indices = []
    for i, event in enumerate(events):
        if event['action_type'] == 'SERVE':
            serve_indices.append(i)
    
    if not serve_indices:
        return []
    
    # Group into rallies
    rallies = []
    for rally_idx, serve_idx in enumerate(serve_indices):
        next_serve_idx = serve_indices[rally_idx + 1] if rally_idx + 1 < len(serve_indices) else len(events)
        rally_events = events[serve_idx:next_serve_idx]
        rallies.append({
            'rally_number': rally_idx + 1,
            'events': rally_events,
            'serve_event': events[serve_idx]
        })
    
    # Process pre-rally substitutions
    if serve_indices[0] > 0:
        for event in events[:serve_indices[0]]:
            if event['action_type'] in ('SUBSTITUTION', 'LIBERO_REPLACEMENT'):
                team_id = event['team_id']
                player_in_id = event['player_in_id']
                player_out_id = event['player_out_id']
                if team_id and player_in_id and player_out_id:
                    lineup = lineups.get(team_id, {})
                    for pos, pid in lineup.items():
                        if pid == player_out_id:
                            lineup[pos] = player_in_id
                            break
    
    
    results = []
    pending_subs = []  # Substitutions to apply at start of next rally
    
    for rally in rallies:
        rally_num = rally['rally_number']
        rally_events = rally['events']
        serve_event = rally['serve_event']
        
        # Apply PENDING substitutions from PREVIOUS rally (BEFORE checking server)
        for sub_event in pending_subs:
            team_id = sub_event['team_id']
            player_in_id = sub_event['player_in_id']
            player_out_id = sub_event['player_out_id']
            
            if team_id and player_in_id and player_out_id:
                lineup = lineups.get(team_id, {})
                for pos, pid in lineup.items():
                    if pid == player_out_id:
                        lineup[pos] = player_in_id
                        if verbose:
                            action_type = sub_event['action_type']
                            prefix = "[SUB]" if action_type == 'SUBSTITUTION' else "[LIB]"
                            print(f"  {prefix} T{team_id} P{pos}: #{player_out_id} -> #{player_in_id}")
                        break
        pending_subs = []  # Clear after applying
        
        # Find server and rotate to P1
        serving_team_id = serve_event['team_id']
        server_player_id = serve_event['player_id']
        
        lineup = lineups.get(serving_team_id, {})
        server_pos = find_player_position(lineup, server_player_id)
        
        # Rotate until server is at P1
        rotations_needed = 0
        if server_pos is None:
            # Server not found - mark with -1 rotations (substitution issue)
            if verbose:
                print(f"  Rally {rally_num}: Server #{server_player_id} not found in lineup!")
            rotations_needed = -1
        else:
            while server_pos != 1 and rotations_needed < 6:
                lineup = rotate_lineup(lineup)
                lineups[serving_team_id] = lineup
                server_pos = find_player_position(lineup, server_player_id)
                rotations_needed += 1
            
            if verbose and rotations_needed > 0:
                print(f"  Rally {rally_num}: T{serving_team_id} rotated {rotations_needed}x")
        
        # Collect substitutions from THIS rally (to apply at start of NEXT rally)
        for event in rally_events:
            if event['action_type'] in ('SUBSTITUTION', 'LIBERO_REPLACEMENT'):
                pending_subs.append({
                    'action_type': event['action_type'],
                    'team_id': event['team_id'],
                    'player_in_id': event['player_in_id'],
                    'player_out_id': event['player_out_id']
                })
        
        # Save for both teams
        for team_id in [home_team_id, away_team_id]:
            is_serving = (team_id == serving_team_id)
            team_lineup = lineups.get(team_id, {})
            
            result = {
                'match_id': match_id,
                'match_external_id': match_external_id,
                'set_number': set_number,
                'event_id': serve_event['event_id'],
                'team_id': team_id,
                'team_name': team_names.get(team_id),
                'rally_number': rally_num,
                'serving_player_id': server_player_id if is_serving else None,
                'p1': team_lineup.get(1),
                'p2': team_lineup.get(2),
                'p3': team_lineup.get(3),
                'p4': team_lineup.get(4),
                'p5': team_lineup.get(5),
                'p6': team_lineup.get(6),
                'season': season,
                'serving_team_id': serving_team_id,
                'validation': 'MATCH' if (is_serving and server_pos == 1) else ('NOT_FOUND' if rotations_needed == -1 else None),
                'is_serving': is_serving,
                'rotations_needed': rotations_needed if is_serving else 0
            }
            results.append(result)
    
    return results

def save_rotations(conn, results):
    """Save rotation results to simple_rotations table."""
    cursor = conn.cursor()
    
    # Delete existing results for this match/set
    if results:
        match_id = results[0]['match_id']
        set_number = results[0]['set_number']
        cursor.execute("DELETE FROM simple_rotations WHERE match_id = ? AND set_number = ?", 
                      (match_id, set_number))
    
    # Insert new results
    for result in results:
        cursor.execute("""
            INSERT INTO simple_rotations (
                match_id, match_external_id, set_number, team_id,
                rally_number, serving_player_id, p1, p2, p3, p4, p5, p6,
                season, serving_team_id, validation, is_serving, rotations_needed
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            result['match_id'], result['match_external_id'], result['set_number'],
            result['team_id'],
            result['rally_number'], result['serving_player_id'],
            result['p1'], result['p2'], result['p3'], result['p4'], result['p5'], result['p6'],
            result['season'], result['serving_team_id'], result['validation'],
            result['is_serving'], result['rotations_needed']
        ))
    
    conn.commit()

def process_match(match_id, set_number=None):
    """Process entire match or specific set."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get match info
    cursor.execute("SELECT home_team_id, away_team_id FROM matches WHERE match_id = ?", (match_id,))
    match = cursor.fetchone()
    if not match:
        print(f"Match {match_id} not found")
        return
    
    home_team_id = match['home_team_id']
    away_team_id = match['away_team_id']
    
    # Get sets
    if set_number:
        sets = [set_number]
    else:
        cursor.execute("SELECT DISTINCT set_number FROM events WHERE match_id = ? ORDER BY set_number", (match_id,))
        sets = [row['set_number'] for row in cursor.fetchall()]
    
    print(f"Processing Match {match_id} with server-chasing algorithm...")
    
    for sn in sets:
        results = process_set_server_chasing(conn, match_id, sn, home_team_id, away_team_id, verbose=True)
        
        if results:
            save_rotations(conn, results)
            serving_results = [r for r in results if r['is_serving']]
            matches = sum(1 for r in serving_results if r['validation'] == 'MATCH')
            total = len(serving_results)
            total_rotations = sum(r['rotations_needed'] for r in serving_results)
            print(f"  Set {sn}: {matches}/{total} ({matches/total*100:.1f}%) - {total_rotations} rotations")
    
    conn.close()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python generate_rotations_server_chasing.py <match_id> [set_number]")
        sys.exit(1)
    
    match_id = int(sys.argv[1])
    set_number = int(sys.argv[2]) if len(sys.argv) > 2 else None
    
    process_match(match_id, set_number)
