
import json
import bs4
import sqlite3
import os

DB_PATH = 'data/volley_fanatics.db'
DUMP_FILE = 'match_data_dump.json'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def map_action(description):
    """Maps raw description to action_type and result."""
    desc_lower = description.lower()
    action_type = None
    result = None

    if 'zdobywa punkt' in desc_lower:
        result = 'POINT'
        if 'atak' in desc_lower: action_type = 'ATTACK'
        elif 'blok' in desc_lower: action_type = 'BLOCK'
        elif 'zagrywka' in desc_lower or 'as' in desc_lower: action_type = 'SERVE'
    elif 'błąd' in desc_lower or 'aut' in desc_lower or 'siatka' in desc_lower:
        result = 'ERROR'
        if 'zagrywka' in desc_lower: action_type = 'SERVE'
        elif 'atak' in desc_lower: action_type = 'ATTACK'
        elif 'przyjęcie' in desc_lower: action_type = 'RECEPTION'
    
    if 'zagrywka' in desc_lower and not action_type: action_type = 'SERVE'
    elif 'przyjęcie' in desc_lower:
        if not action_type: action_type = 'RECEPTION'
        elif 'pozytywne' in desc_lower: result = 'POSITIVE'
        elif 'negatywne' in desc_lower: result = 'NEGATIVE'
        elif 'perfekcyjne' in desc_lower: result = 'PERFECT'
        elif '3 metr' in desc_lower: result = '3M'
        elif 'piłka wraca' in desc_lower: result = 'SLASH'
    elif 'atak' in desc_lower:
        if not action_type: action_type = 'ATTACK'
        if 'zablokowany' in desc_lower: result = 'BLOCKED'
    elif 'blok' in desc_lower and not action_type: action_type = 'BLOCK'
    elif 'wystawa' in desc_lower: action_type = 'SET'
    elif 'obrona' in desc_lower: action_type = 'DIG'
    elif 'freeball' in desc_lower: action_type = 'FREEBALL'
    
    return action_type, result

def parse_set_html(html_content, set_number, home_team, away_team, home_players, away_players):
    soup = bs4.BeautifulSoup(html_content, 'html.parser')
    events = []
    
    # Iterate over the generic event wrappers to maintain order
    event_wrappers = soup.find_all('vsw-event-new-play-by-play')
    print(f"  Set {set_number}: Found {len(event_wrappers)} event wrappers.")

    last_score_home = 0
    last_score_away = 0

    for event_idx, wrapper in enumerate(event_wrappers):
        # Check for Rally
        rally = wrapper.find('vsw-rally-new-play-by-play')
        if rally:
            header = rally.find('vsw-header-new-play-by-play')
            current_set_score_home = last_score_home
            current_set_score_away = last_score_away
            
            if header:
                scores = header.select('.point-container-text')
                if len(scores) >= 2:
                    try:
                        current_set_score_home = int(scores[0].get_text(strip=True))
                        current_set_score_away = int(scores[1].get_text(strip=True))
                        last_score_home = current_set_score_home
                        last_score_away = current_set_score_away
                    except ValueError: pass
            
            rows = rally.find_all('vsw-row-new-play-by-play')
            for row_idx, row in enumerate(rows):
                try:
                    description = row.select_one('.description')
                    desc_text = description.get_text(strip=True) if description else ""
                    
                    row_classes = row.attrs.get('class', [])
                    is_away = 'right' in row_classes or 'right' in row.attrs
                    
                    team_side = 'away' if is_away else 'home'
                    club_name = away_team if is_away else home_team
                    
                    player_elem = row.select_one('.heading-text')
                    raw_player_name = player_elem.get_text(strip=True) if player_elem else "System"
                    
                    number_elem = row.select_one('.shirt-number')
                    shirt_text = number_elem.get_text(strip=True) if number_elem else None
                    
                    is_player_action = False
                    if shirt_text and any(char.isdigit() for char in shirt_text):
                        is_player_action = True
                        player_number = shirt_text
                    else:
                        player_number = None

                    final_player_name = None
                    if is_player_action:
                        final_player_name = raw_player_name
                        if player_number:
                            if team_side == 'home' and player_number in home_players:
                                final_player_name = home_players[player_number]
                            elif team_side == 'away' and player_number in away_players:
                                final_player_name = away_players[player_number]
                    else:
                        final_player_name = None 
                    
                    action_type, result = map_action(desc_text)
                    
                    event = {
                        'set_number': set_number,
                        'set_score_home': current_set_score_home,
                        'set_score_away': current_set_score_away,
                        'club': club_name,
                        'player_full_name': final_player_name,
                        'player_number': player_number,
                        'player_out_full_name': None,
                        'player_out_number': None,
                        'action_description': desc_text,
                        'action_type': action_type,
                        'result': result,
                        'team_side': team_side
                    }
                    events.append(event)
                except Exception as e:
                    continue
            continue 

        # Check for Substitution
        sub = wrapper.find('vsw-substitution-new-play-by-play')
        if sub:
            double_row = sub.find('vsw-double-row-new-play-by-play')
            if double_row:
                sub_rows = double_row.select('.double-row-sub')
                for sub_row in sub_rows:
                    team_row = sub.find('vsw-row-new-play-by-play')
                    is_away = False
                    if team_row:
                        is_away = 'right' in team_row.attrs.get('class', []) or 'right' in team_row.attrs
                    
                    team_side = 'away' if is_away else 'home'
                    club_name = away_team if is_away else home_team
                    
                    names = [n.get_text(strip=True) for n in sub_row.select('.heading-text')]
                    numbers = [n.get_text(strip=True) for n in sub_row.select('.shirt-number')]
                    
                    if len(names) >= 2:
                        name_out = names[0]
                        name_in = names[1]
                        
                        num_out = numbers[0] if len(numbers) >= 1 else None
                        num_in = numbers[1] if len(numbers) >= 2 else None
                        
                        final_name_out = name_out
                        final_name_in = name_in
                        
                        if num_out:
                            if team_side == 'home' and num_out in home_players: final_name_out = home_players[num_out]
                            elif team_side == 'away' and num_out in away_players: final_name_out = away_players[num_out]
                        
                        if num_in:
                            if team_side == 'home' and num_in in home_players: final_name_in = home_players[num_in]
                            elif team_side == 'away' and num_in in away_players: final_name_in = away_players[num_in]

                        event = {
                            'set_number': set_number,
                            'set_score_home': last_score_home,
                            'set_score_away': last_score_away,
                            'club': club_name,
                            'player_full_name': final_name_in,
                            'player_number': num_in,
                            'player_out_full_name': final_name_out,
                            'player_out_number': num_out,
                            'action_description': "Substitution",
                            'action_type': "SUBSTITUTION",
                            'result': None,
                            'team_side': team_side
                        }
                        events.append(event)
            continue

        # Check for Libero Replacement
        libero = wrapper.find('vsw-libero-new-play-by-play')
        if libero:
            players_wrap = libero.select_one('.players-wrap')
            is_away = False
            if players_wrap and ('right' in players_wrap.attrs or 'right' in players_wrap.get('class', [])):
                is_away = True
            elif libero.select_one('.right'):
                is_away = True
            
            team_side = 'away' if is_away else 'home'
            club_name = away_team if is_away else home_team

            player_items = libero.select('.player-item')
            if len(player_items) >= 2:
                p1_name = player_items[0].select_one('.title').get_text(strip=True)
                p2_name = player_items[1].select_one('.title').get_text(strip=True)
                
                event = {
                    'set_number': set_number,
                    'set_score_home': last_score_home,
                    'set_score_away': last_score_away,
                    'club': club_name,
                    'player_full_name': p2_name,
                    'player_number': None,
                    'player_out_full_name': p1_name,
                    'player_out_number': None,
                    'action_description': "Libero Replacement",
                    'action_type': "LIBERO_REPLACEMENT",
                    'result': None,
                    'team_side': team_side
                }
                events.append(event)

    return events

def save_to_db(match_info, all_events):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        def get_or_create_team(name):
            cursor.execute("SELECT id FROM teams WHERE name = ?", (name,))
            row = cursor.fetchone()
            if row: return row['id']
            cursor.execute("INSERT INTO teams (name) VALUES (?)", (name,))
            return cursor.lastrowid

        home_team_id = get_or_create_team(match_info['home_team'])
        away_team_id = get_or_create_team(match_info['away_team'])

        cursor.execute("SELECT id FROM matches WHERE home_team_id=? AND away_team_id=? ORDER BY id DESC LIMIT 1", 
                       (home_team_id, away_team_id))
        match_row = cursor.fetchone()
        
        if match_row:
            match_id = match_row['id']
            cursor.execute("DELETE FROM events WHERE match_id = ?", (match_id,))
            print(f"Updating match ID: {match_id}")
        else:
            cursor.execute("""
                INSERT INTO matches (home_team_id, away_team_id, result_home, result_away, status, date)
                VALUES (?, ?, ?, ?, 'FINISHED', CURRENT_TIMESTAMP)
            """, (home_team_id, away_team_id, match_info['home_score'], match_info['away_score']))
            match_id = cursor.lastrowid
            print(f"Created new match ID: {match_id}")

        for i, ev in enumerate(all_events):
            player_id = None
            player_in_id = None
            player_out_id = None
            
            def get_player_id(name, number, team_id):
                if not name or name == "System": return None
                if number:
                    cursor.execute("SELECT id FROM players WHERE name = ? AND team_id = ?", (name, team_id))
                else:
                    cursor.execute("SELECT id FROM players WHERE name = ? AND team_id = ?", (name, team_id))
                
                p_row = cursor.fetchone()
                if p_row: return p_row['id']
                
                cursor.execute("INSERT INTO players (name, team_id, jersey_number) VALUES (?, ?, ?)", 
                               (name, team_id, number))
                return cursor.lastrowid

            team_id = away_team_id if ev['team_side'] == 'away' else home_team_id
            
            player_id = get_player_id(ev['player_full_name'], ev['player_number'], team_id)
            
            if ev['action_type'] in ['SUBSTITUTION', 'LIBERO_REPLACEMENT']:
                player_in_id = player_id
            
            if ev['player_out_full_name']:
                player_out_id = get_player_id(ev['player_out_full_name'], ev['player_out_number'], team_id)
            
            ext_id = f"M{match_id}_S{ev['set_number']}_E{i}"

            cursor.execute("""
                INSERT INTO events (
                    match_id, external_id, set_number, 
                    player_id, player_name, 
                    player_in_id, player_in_name,
                    player_out_id, player_out_name,
                    team_id, team_name,
                    action_type, result, score_home_at_time, score_away_at_time, description
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                match_id, 
                ext_id,
                ev['set_number'],
                player_id,
                ev['player_full_name'],
                player_in_id,
                ev['player_full_name'] if player_in_id else None,
                player_out_id,
                ev['player_out_full_name'],
                team_id,
                ev['club'],
                ev['action_type'],
                ev['result'],
                ev['set_score_home'],
                ev['set_score_away'],
                ev['action_description']
            ))

        conn.commit()
        print(f"Saved {len(all_events)} events to database.")

    except Exception as e:
        conn.rollback()
        print(f"Database Error: {e}")
    finally:
        conn.close()

def main():
    if not os.path.exists(DUMP_FILE):
        print(f"Error: {DUMP_FILE} not found. Run selenium_scraper.py first.")
        return

    with open(DUMP_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if not data:
        print("No data found in dump file.")
        return

    # Use the first set to extract match info and lineups (assuming they are consistent)
    first_set_html = data[0]['html']
    soup = bs4.BeautifulSoup(first_set_html, 'html.parser')
    
    # Extract Match Info
    try:
        teams = soup.select('div.top-bar-play-by-play div.team-name div.name-long')
        if len(teams) >= 2:
            home_team = teams[0].get_text(strip=True)
            away_team = teams[1].get_text(strip=True)
        else:
            home_team = "Unknown Home"
            away_team = "Unknown Away"

        score_element = soup.select_one('div.top-bar-play-by-play div.score div.value span')
        match_score = score_element.get_text(strip=True) if score_element else "0-0"
        try:
            home_score_final, away_score_final = map(int, match_score.split('-'))
        except ValueError:
            home_score_final, away_score_final = 0, 0
            
    except Exception as e:
        print(f"Error parsing match header: {e}")
        return

    match_info = {
        'home_team': home_team,
        'away_team': away_team,
        'home_score': home_score_final,
        'away_score': away_score_final
    }
    print(f"Match: {home_team} vs {away_team} ({home_score_final}-{away_score_final})")

    # Extract Lineups (Players)
    home_players = {}
    away_players = {}
    
    lineup = soup.select_one('vsw-lineup-new-play-by-play')
    if lineup:
        cols = lineup.select('.team-col')
        if len(cols) >= 2:
            for p in cols[0].select('.player-row'):
                num_elem = p.select_one('.badge-number')
                name_elem = p.select_one('.player-name')
                if num_elem and name_elem:
                    home_players[num_elem.get_text(strip=True)] = name_elem.get_text(strip=True)
            
            for p in cols[1].select('.player-row'):
                num_elem = p.select_one('.badge-number')
                name_elem = p.select_one('.player-name')
                if num_elem and name_elem:
                    away_players[num_elem.get_text(strip=True)] = name_elem.get_text(strip=True)
    
    print(f"Players mapped: Home={len(home_players)}, Away={len(away_players)}")

    # Process all sets
    all_events = []
    for set_data in data:
        set_num = set_data['set_index']
        print(f"Parsing Set {set_num}...")
        events = parse_set_html(set_data['html'], set_num, home_team, away_team, home_players, away_players)
        all_events.extend(events)
        
    save_to_db(match_info, all_events)

if __name__ == "__main__":
    main()
