"""
Algorytm śledzenia rotacji siatkarskich v2 (Server-Chasing Algorithm)

Ten skrypt śledzi pozycje zawodników (P1-P6) podczas meczu.

ALGORYTM:
1. Załaduj początkowy skład z tabeli set_lineups
2. Dla każdego wydarzenia w kolejności chronologicznej:
   - Najpierw przetwórz zmiany (SUBSTITUTION/LIBERO_REPLACEMENT)
   - Potem przetwórz wydarzenia w akcji
   - Przy POINT_SCORED:
     * Jeśli drużyna punktująca == serwująca: brak rotacji (ta sama serwuje dalej)
     * Jeśli drużyna punktująca != serwująca: punktująca rotuje (sideout)
   - Pierwsza akcja: wykryj serwującą drużynę ze zdarzenia SERVE
   - Kolejne akcje: wykryj sideout po zmianie drużyny w POINT_SCORED

Kluczowe reguły siatkwki:
- Serwujący = zawodnik na pozycji P1
- Rotacja: wszyscy przesuwają się o 1 pozycję (P2->P1, P3->P2, ..., P1->P6)
- Rotuje tylko drużyna, która odzyskała serwis (sideout)

Wyjście: Tabela simple_rotations z pozycjami P1-P6 dla każdej akcji
"""

import sqlite3
import sys
import os

# Ścieżka do bazy danych (względem lokalizacji tego pliku)
# scripts/analysis/simple_rotation.py -> ../../data/volley_fanatics.db
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
    'data', 'volley_fanatics.db'
)


def get_db_connection():
    """Zwraca połączenie z bazą danych z Row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Dostęp do kolumn po nazwie
    return conn


def rotate_lineup(lineup):
    """
    Wykonuje rotację składu zgodnie z regułami siatkwki.
    
    Kierunek rotacji (patrząc od góry boiska):
      P2 -> P1 (serwujący)
      P3 -> P2
      P4 -> P3
      P5 -> P4
      P6 -> P5
      P1 -> P6
    
    Argumenty:
        lineup (dict): Słownik {pozycja: player_id} gdzie pozycja = 1-6
        
    Zwraca:
        dict: Nowy skład po rotacji
        
    Przykład:
        >>> lineup = {1: 'A', 2: 'B', 3: 'C', 4: 'D', 5: 'E', 6: 'F'}
        >>> rotate_lineup(lineup)
        {1: 'B', 2: 'C', 3: 'D', 4: 'E', 5: 'F', 6: 'A'}
    """
    return {
        1: lineup[2],  # P2 -> P1 (nowy serwujący)
        2: lineup[3],  # P3 -> P2
        3: lineup[4],  # P4 -> P3
        4: lineup[5],  # P5 -> P4
        5: lineup[6],  # P6 -> P5
        6: lineup[1],  # P1 -> P6 (były serwujący idzie na koniec)
    }

def get_initial_lineup(conn, match_id, set_number, team_id):
    """
    Ładuje początkowy skład z tabeli set_lineups.
    
    Set_lineups zawiera 6 pozycji startowych dla każdej drużyny na początku seta.
    
    Argumenty:
        conn: Połączenie z bazą danych
        match_id: ID meczu
        set_number: Numer seta (1-5)
        team_id: ID drużyny
        
    Zwraca:
        dict {1: player_id, 2: player_id, ...} lub None jeśli brak danych
    """
    cursor = conn.cursor()
    cursor.execute("""
        SELECT position, player_id FROM set_lineups
        WHERE match_id = ? AND set_number = ? AND team_id = ?
    """, (match_id, set_number, team_id))
    
    lineup = {}
    for row in cursor.fetchall():
        lineup[row['position']] = row['player_id']
    
    # Zwracamy tylko jeśli mamy wszystkie 6 pozycji
    return lineup if len(lineup) == 6 else None

def get_events_for_set(conn, match_id, set_number):
    """
    Pobiera wszystkie wydarzenia dla danego seta, posortowane chronologicznie.
    
    Argumenty:
        conn: Połączenie z bazą danych
        match_id: ID meczu
        set_number: Numer seta (1-5)
        
    Zwraca:
        Lista wierszy z tabeli events
    """
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM events
        WHERE match_id = ? AND set_number = ?
        ORDER BY event_number_in_set ASC
    """, (match_id, set_number))
    return cursor.fetchall()


def get_match_info(conn, match_id):
    """
    Pobiera informacje o meczu.
    
    Argumenty:
        conn: Połączenie z bazą danych
        match_id: ID meczu
        
    Zwraca:
        Wiersz z tabeli matches lub None
    """
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM matches WHERE id = ?", (match_id,))
    return cursor.fetchone()

def process_set(conn, match_id, set_number, home_team_id, away_team_id, match_external_id=None, season=None, verbose=True):
    """
    Przetwarza jeden set i śledzi rotacje obu drużyn.
    
    GŁOWNA LOGIKA ALGORYTMU:
    1. Ładuje początkowe składy
    2. Grupuje wydarzenia po granicach SERVE (każda akcja = od SERVE do następnego SERVE)
    3. Dla każdej akcji:
       - Aplikuje zaległe zmiany z poprzedniej akcji
       - Waliduje czy serwujący jest na P1
       - Sprawdza kto zdobył punkt
       - Jeśli sideout -> rotuje drużynę która odzyskała serwis
    4. Zapisuje stan rotacji dla obu drużyn
    
    Argumenty:
        conn: Połączenie z bazą danych
        match_id: ID meczu
        set_number: Numer seta (1-5)
        home_team_id: ID gospodarzy
        away_team_id: ID gości
        verbose: Jeśli True, wyświetla informacje debugowe
        
    Zwraca:
        Lista słowników z danymi rotacji dla każdej akcji
    """
    
    # Load initial lineups
    home_lineup = get_initial_lineup(conn, match_id, set_number, home_team_id)
    away_lineup = get_initial_lineup(conn, match_id, set_number, away_team_id)
    
    if not home_lineup or not away_lineup:
        if verbose:
            print(f"  No lineup data for Set {set_number}")
        return []
    
    # Get events
    events = get_events_for_set(conn, match_id, set_number)
    if not events:
        if verbose:
            print(f"  No events for Set {set_number}")
        return []
    
    if verbose:
        print(f"Processing Set {set_number} ({len(events)} events)...")
    
    # State tracking
    lineups = {home_team_id: home_lineup.copy(), away_team_id: away_lineup.copy()}
    
    results = []
    mismatches = 0
    
    # --- Group events by SERVE boundaries ---
    # Sort events by event_number_in_set to ensure chronological order
    sorted_events = sorted(events, key=lambda e: e['event_number_in_set'])
    
    # Find all SERVE events to define rally boundaries
    serve_indices = []
    for i, event in enumerate(sorted_events):
        if event['action_type'] == 'SERVE':
            serve_indices.append(i)
    
    if not serve_indices:
        if verbose:
            print(f"  No SERVE events found in Set {set_number}")
        return []
    
    # Group events into rallies: from SERVE to before next SERVE
    rallies = []
    for rally_idx, serve_idx in enumerate(serve_indices):
        # Rally starts at this SERVE
        # Rally ends before next SERVE (or at end of events)
        next_serve_idx = serve_indices[rally_idx + 1] if rally_idx + 1 < len(serve_indices) else len(sorted_events)
        
        rally_events = sorted_events[serve_idx:next_serve_idx]
        rallies.append({
            'rally_number': rally_idx + 1,  # 1-indexed
            'events': rally_events,
            'serve_event': sorted_events[serve_idx]
        })
    
    # Process pre-rally events (before first SERVE)
    if serve_indices[0] > 0:
        pre_rally_events = sorted_events[:serve_indices[0]]
        for event in pre_rally_events:
            action_type = event['action_type']
            team_id = event['team_id']
            
            if action_type in ('SUBSTITUTION', 'LIBERO_REPLACEMENT'):
                player_in_id = event['player_in_id']
                player_out_id = event['player_out_id']
                if team_id and player_in_id and player_out_id:
                    lineup = lineups.get(team_id, {})
                    for pos, pid in lineup.items():
                        if pid == player_out_id:
                            lineup[pos] = player_in_id
                            if verbose:
                                prefix = "[SUB]" if action_type == 'SUBSTITUTION' else "[LIB]"
                                print(f"  {prefix} T{team_id}: #{player_out_id} -> #{player_in_id} at P{pos}")
                            break
    
    
    # --- Process each rally ---
    pending_subs = []  # Substitutions to apply at start of next rally
    
    for rally_idx, rally in enumerate(rallies):
        rally_num = rally['rally_number']
        rally_events = rally['events']
        serve_event = rally['serve_event']
        
        # Apply pending substitutions from previous rally (BEFORE validation)
        for sub_event in pending_subs:
            action_type = sub_event['action_type']
            team_id = sub_event['team_id']
            player_in_id = sub_event['player_in_id']
            player_out_id = sub_event['player_out_id']
            
            if team_id and player_in_id and player_out_id:
                lineup = lineups.get(team_id, {})
                for pos, pid in lineup.items():
                    if pid == player_out_id:
                        lineup[pos] = player_in_id
                        if verbose:
                            prefix = "[SUB]" if action_type == 'SUBSTITUTION' else "[LIB]"
                            print(f"  {prefix} T{team_id}: #{player_out_id} -> #{player_in_id} at P{pos}")
                        break
        pending_subs = []  # Clear after applying
        
        serving_team_id = serve_event['team_id']
        server_player_id = serve_event['player_id']
        
        # Print initial serve detection
        if rally_num == 1 and verbose:
            print(f"  [SERVE] Initial serving team: {serving_team_id}")
        
        # Validate: server should be at P1 (with current lineup, after applying previous rally's subs)
        if serving_team_id:
            lineup = lineups.get(serving_team_id, {})
            expected_server = lineup.get(1)
            if server_player_id and expected_server and server_player_id != expected_server:
                if verbose:
                    print(f"  [MISMATCH] Event {serve_event['id']}: Server #{server_player_id} is not at P1 (P1 is #{expected_server})")
                mismatches += 1
        
        # Find POINT_SCORED and VIDEO_CHALLENGE in this rally
        point_scored_event = None
        video_challenge_event = None
        
        for event in rally_events:
            if event['action_type'] == 'POINT_SCORED':
                point_scored_event = event
            elif event['action_type'] == 'VIDEO_CHALLENGE':
                video_challenge_event = event
        
        # Check for sideout and apply rotation
        if point_scored_event and serving_team_id:
            point_winner = point_scored_event['team_id']
            
            # Check if VIDEO_CHALLENGE reversed the point
            if video_challenge_event and video_challenge_event['result'] == 'TEAM_RIGHT':
                # TEAM_RIGHT means challenging team was right, point is reversed
                # Determine the other team
                other_team_id = away_team_id if point_winner == home_team_id else home_team_id
                if verbose:
                    print(f"  [VIDEO_CHALLENGE] Rally {rally_num}: Point reversed from T{point_winner} to T{other_team_id}")
                point_winner = other_team_id
            
            if point_winner and point_winner != serving_team_id:
                # Sideout! Point winner rotates
                if point_winner in lineups:
                    lineups[point_winner] = rotate_lineup(lineups[point_winner])
                    if verbose:
                        print(f"  [ROTATE] Rally {rally_num}: Team {point_winner} rotates (sideout)")
        
        # Collect substitutions/libero from this rally (to apply at start of NEXT rally)
        for event in rally_events:
            if event['action_type'] in ('SUBSTITUTION', 'LIBERO_REPLACEMENT'):
                pending_subs.append(event)
        
        # Save rotation state for both teams (only for rallies with SERVE)
        if serve_event:
            serving_lineup = lineups.get(serving_team_id, {})
            serving_result = {
                'match_id': match_id,
                'match_external_id': match_external_id,
                'season': season,
                'set_number': set_number,
                'rally_number': rally_num,
                'event_id': serve_event['id'],
                'team_id': serving_team_id,
                'serving_team_id': serving_team_id,
                'serving_player_id': server_player_id,
                'is_serving': True,
                'p1': serving_lineup.get(1),
                'p2': serving_lineup.get(2),
                'p3': serving_lineup.get(3),
                'p4': serving_lineup.get(4),
                'p5': serving_lineup.get(5),
                'p6': serving_lineup.get(6),
                'validation': 'MATCH' if server_player_id == serving_lineup.get(1) else 'MISMATCH'
            }
            results.append(serving_result)
            
            # Save for receiving team
            receiving_team_id = away_team_id if serving_team_id == home_team_id else home_team_id
            receiving_lineup = lineups.get(receiving_team_id, {})
            receiving_result = {
                'match_id': match_id,
                'match_external_id': match_external_id,
                'season': season,
                'set_number': set_number,
                'rally_number': rally_num,
                'event_id': serve_event['id'],
                'team_id': receiving_team_id,
                'serving_team_id': serving_team_id,
                'serving_player_id': None,
                'is_serving': False,
                'p1': receiving_lineup.get(1),
                'p2': receiving_lineup.get(2),
                'p3': receiving_lineup.get(3),
                'p4': receiving_lineup.get(4),
                'p5': receiving_lineup.get(5),
                'p6': receiving_lineup.get(6),
                'validation': None
            }
            results.append(receiving_result)
    
    if verbose:
        serving_results = [r for r in results if r.get('is_serving', True)]
        total_serves = len(serving_results)
        matches = sum(1 for r in serving_results if r['validation'] == 'MATCH')
        print(f"  Set {set_number}: {matches}/{total_serves} serves match ({100*matches/total_serves:.1f}% accuracy)" if total_serves > 0 else f"  Set {set_number}: No serves")
    
    return results

def save_rotations(conn, results):
    """
    Zapisuje wyniki rotacji do bazy danych.
    
    Argumenty:
        conn: Połączenie z bazą danych
        results: Lista słowników z danymi rotacji z process_set()
        
    Efekt uboczny:
        Wstawia/aktualizuje wiersze w tabeli simple_rotations
    """
    cursor = conn.cursor()
    
    for r in results:
        # Check if record exists for this match/set/rally/team combo
        cursor.execute("""
            SELECT simple_rotation_id FROM simple_rotations 
            WHERE match_id = ? AND set_number = ? AND rally_number = ? AND team_id = ?
        """, (r['match_id'], r['set_number'], r['rally_number'], r['team_id']))
        
        existing = cursor.fetchone()
        
        if existing:
            # Update existing record
            cursor.execute("""
                UPDATE simple_rotations SET
                    match_external_id = ?, season = ?, serving_team_id = ?, 
                    serving_player_id = ?, is_serving = ?,
                    p1 = ?, p2 = ?, p3 = ?, p4 = ?, p5 = ?, p6 = ?, validation = ?
                WHERE simple_rotation_id = ?
            """, (r.get('match_external_id'), r.get('season'), r['serving_team_id'],
                  r['serving_player_id'], r.get('is_serving', True),
                  r['p1'], r['p2'], r['p3'], r['p4'], r['p5'], r['p6'], 
                  r['validation'], existing[0]))
        else:
            # Insert new record (simple_rotation_id is auto-generated)
            cursor.execute("""
                INSERT INTO simple_rotations 
                (match_id, match_external_id, season, set_number, rally_number, team_id,
                 serving_team_id, serving_player_id, is_serving, p1, p2, p3, p4, p5, p6, validation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (r['match_id'], r.get('match_external_id'), r.get('season'), 
                  r['set_number'], r['rally_number'], r['team_id'],
                  r['serving_team_id'], r['serving_player_id'], r.get('is_serving', True),
                  r['p1'], r['p2'], r['p3'], r['p4'], r['p5'], r['p6'], r['validation']))
    
    conn.commit()

def process_match(match_id, set_number=None, verbose=True):
    """Process a match (all sets or specific set)"""
    conn = get_db_connection()
    
    match = get_match_info(conn, match_id)
    if not match:
        print(f"Match {match_id} not found")
        conn.close()
        return
    
    home_team_id = match['home_team_id']
    away_team_id = match['away_team_id']
    match_external_id = match['match_url_id']  # This is the real external ID
    season = match['season']
    
    # Clear old rotations for this match
    cursor = conn.cursor()
    if set_number:
        cursor.execute("DELETE FROM simple_rotations WHERE match_id = ? AND set_number = ?", (match_id, set_number))
    else:
        cursor.execute("DELETE FROM simple_rotations WHERE match_id = ?", (match_id,))
    conn.commit()
    
    # Determine which sets to process
    cursor.execute("SELECT DISTINCT set_number FROM events WHERE match_id = ? ORDER BY set_number", (match_id,))
    sets = [row[0] for row in cursor.fetchall()]
    
    if set_number:
        sets = [set_number] if set_number in sets else []
    
    all_results = []
    for sn in sets:
        results = process_set(conn, match_id, sn, home_team_id, away_team_id, match_external_id, season, verbose)
        all_results.extend(results)
        
        if results:
            save_rotations(conn, results)
            if verbose:
                print(f"Saved rotations for Set {sn}.")
    
    conn.close()
    return all_results

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python simple_rotation.py <match_id> [set_number]")
        sys.exit(1)
    
    match_id = int(sys.argv[1])
    set_number = int(sys.argv[2]) if len(sys.argv) > 2 else None
    
    process_match(match_id, set_number)
