"""
Wyszukiwarka sekwencji wydarzeń siatkarskich (Sequence Finder).

Ten moduł umożliwia wyszukiwanie wzorców wydarzeń w meczach siatkarskich,
np. "Serwis -> Negatywne przyjęcie -> Atak -> Zablokowany".

Przykład użycia:
    from volley.sequence_finder import SequenceFinder
    
    finder = SequenceFinder('data/volley_fanatics.db')
    
    # Szukaj: Serwis -> Negatywne przyjęcie
    seq = [
        {'action_type': 'SERVE'},
        {'action_type': 'RECEPTION', 'result': 'NEGATIVE'}
    ]
    matches = finder.find_sequence(seq)
    print(f"Znaleziono {len(matches)} wystąpień")
"""
import sqlite3
import pandas as pd
import warnings
import os

# Wyciszenie ostrzeżeń bibliotek (FutureWarning, UserWarning)
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning)


class SequenceFinder:
    """
    Klasa do wyszukiwania sekwencji wydarzeń w danych meczowych.
    
    Ładuje dane z bazy SQLite i umożliwia elastyczne wyszukiwanie
    wzorców z filtrami na drużynę, zawodnika, sezon, rotację.
    
    Atrybuty:
        db_path (str): Ścieżka do bazy danych SQLite
        events (DataFrame): Wszystkie wydarzenia posortowane chronologicznie
        rotations (DataFrame): Dane o rotacjach z tabeli simple_rotations
        players (DataFrame): Dane o zawodnikach z pozycjami
    """
    
    def __init__(self, db_path):
        """
        Inicjalizuje SequenceFinder i ładuje dane z bazy.
        
        Argumenty:
            db_path (str): Ścieżka do pliku bazy danych SQLite
            
        Wyjątki:
            FileNotFoundError: Jeśli baza danych nie istnieje
        """
        self.db_path = db_path
        self.events = self._load_data()        # Główne dane wydarzeń
        self.rotations = self._load_rotations() # Dane o rotacjach
        self.players = self._load_players()     # Dane o zawodnikach
        
        # === Zoptymalizowane struktury lookup (budowane raz, używane wielokrotnie) ===
        
        # Set ID rozgrywających - O(1) zamiast O(n) DataFrame scan
        self._setter_ids = set(
            self.players[self.players['position'] == 'Rozgrywajacy']['id'].tolist()
        )
        
        # Dict rotacji: (match_id, set_number, rally_number) -> list of rotation row dicts
        # Eliminuje wielokrotne DataFrame.loc[] filtrowanie wewnątrz hot-loop
        self._rotation_lookup = {}
        for _, row in self.rotations.iterrows():
            key = (row['match_id'], row['set_number'], row['rally_number'])
            if key not in self._rotation_lookup:
                self._rotation_lookup[key] = []
            self._rotation_lookup[key].append(row.to_dict())
        
        # Pre-grouped events as list of dicts per rally - budowane raz
        self._rallies_cache = {}
        for rally_key, group in self.events.groupby(['match_id', 'set_number', 'rally_number']):
            self._rallies_cache[rally_key] = {
                'events': group.to_dict('records'),
                'indices': group.index.tolist()
            }
    
    def _load_data(self):
        """
        Ładuje wszystkie wydarzenia z bazy danych.
        
        Wykonuje JOIN z tabelą matches aby pobrać sezon.
        Sortuje chronologicznie: mecz -> set -> rally -> id wydarzenia.
        
        Zwraca:
            pandas.DataFrame z wydarzeniami
        """
        if not os.path.exists(self.db_path):
            raise FileNotFoundError(f"Baza danych nie istnieje: {self.db_path}")
        
        conn = sqlite3.connect(self.db_path)
        
        # Zapytanie SQL - łączymy z matches aby pobrać sezon
        query = """
            SELECT e.match_id, e.set_number, e.rally_number, e.event_id as id, e.team_id, 
                   e.action_type, e.result, e.description, e.team_name, e.player_name, 
                   e.player_id, e.match_external_id, e.score_home_at_time, e.score_away_at_time, m.season
            FROM events e
            LEFT JOIN matches m ON e.match_external_id = m.match_url_id
            ORDER BY e.match_id, e.set_number, e.rally_number, e.event_id
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    
    def _load_rotations(self):
        """
        Ładuje dane o rotacjach z tabeli simple_rotations.
        
        Rotacje zawierają informację o ustawieniu zawodników (P1-P6)
        i która drużyna serwuje w danej akcji.
        
        Zwraca:
            pandas.DataFrame z rotacjami
        """
        conn = sqlite3.connect(self.db_path)
        query = """
            SELECT sr.match_id, sr.set_number, sr.rally_number, sr.team_id, t.name as team_name,
                   sr.p1, sr.p2, sr.p3, sr.p4, sr.p5, sr.p6, sr.is_serving
            FROM simple_rotations sr
            LEFT JOIN teams t ON sr.team_id = t.team_id
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    
    def _load_players(self):
        """
        Ładuje dane o zawodnikach z ich pozycjami.
        
        Potrzebne do określenia numeru rotacji
        (rotacja = pozycja rozgrywającego, 1-6).
        
        Zwraca:
            pandas.DataFrame z zawodnikami (tylko ci z pozycją)
        """
        conn = sqlite3.connect(self.db_path)
        query = """
            SELECT player_id as id, name, position
            FROM players
            WHERE position IS NOT NULL
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    
    def _get_rotation_number(self, rotation_row):
        """
        Określa numer rotacji (1-6) na podstawie pozycji rozgrywającego.
        
        W siatkówce "rotacja 1" oznacza, że rozgrywający jest na pozycji 1 (P1).
        Używa pre-cached set _setter_ids dla O(1) lookup.
        
        Argumenty:
            rotation_row: Wiersz z tabeli simple_rotations (dict lub Series)
            
        Zwraca:
            int 1-6 jeśli znaleziono rozgrywającego, None w przeciwnym razie
        """
        # Iterujemy przez pozycje P1-P6, sprawdzamy set zamiast DataFrame
        for pos_num, col in enumerate(['p1', 'p2', 'p3', 'p4', 'p5', 'p6'], 1):
            player_id = rotation_row[col]
            
            if pd.isna(player_id):
                continue
            
            # O(1) lookup zamiast O(n) DataFrame filtrowania
            if player_id in self._setter_ids:
                return pos_num  # Znaleziono! Numer rotacji = pozycja rozgrywającego
        
        return None  # Nie znaleziono rozgrywającego

    def find_sequence(self, steps, filters=None, debug=False):
        """
        Główna metoda wyszukująca sekwencje wydarzeń.
        
        Przeszukuje wszystkie akcje (rally) w bazie i znajduje te,
        które pasują do podanego wzorca.
        
        Argumenty:
            steps (list): Lista słowników definiujących kryteria każdego kroku.
                Każdy słownik może zawierać:
                - action_type: Typ akcji (SERVE, RECEPTION, ATTACK, etc.)
                - result: Wynik (POINT, ERROR, PERFECT, NEGATIVE, etc.)
                - team: 'same' (ta sama drużyna) lub 'opponent' (przeciwnik)
                - player: Nazwa zawodnika
                - player_position: Pozycja zawodnika (P1-P6)
                
            filters (dict): Opcjonalne filtry globalne:
                - season: Sezon (np. "2025/2026")
                - team_name: Nazwa drużyny
                - player_name: Nazwa zawodnika (uczestniczy w sekwencji)
                - match_id: ID meczu z plusliga.pl
                - rotation_number: Numer rotacji (1-6)
                - rally_outcome: Wynik akcji (np. "ATTACK:POINT")
                - rally_last_team: Która drużyna zakończyła akcję
                
            debug (bool): Jeśli True, wyświetla informacje debugowe
            
        Zwraca:
            Lista krotek (rally_key, end_index, team_id) dla każdego dopasowania
        """
        matches = []
        n_steps = len(steps)
        
        if n_steps == 0:
            return matches
        
        # === OPTYMALIZACJA: Pre-filtrowanie events przed iteracją ===
        # Jeśli mamy filtry season/match_id, iterujemy TYLKO po pasujących rally
        # zamiast sprawdzać w每ym sliding window offset
        
        # Determine which rally cache to use
        rallies_to_search = self._rallies_cache
        
        if filters:
            filter_season = filters.get('season')
            filter_match = filters.get('match_id')
            
            need_prefilter = (
                (filter_season and filter_season != 'Any') or
                (filter_match and filter_match != 'Any')
            )
            
            if need_prefilter:
                # Pre-filter events DataFrame, then rebuild rally groups
                filtered_events = self.events
                
                if filter_season and filter_season != 'Any':
                    filtered_events = filtered_events[filtered_events['season'] == filter_season]
                
                if filter_match and filter_match != 'Any':
                    filtered_events = filtered_events[
                        filtered_events['match_external_id'].astype(str) == str(filter_match)
                    ]
                
                if len(filtered_events) == 0:
                    return matches
                
                # If filter didn't reduce the dataset, skip expensive rebuild
                if len(filtered_events) < len(self.events):
                    # Build temporary rally groups from filtered data
                    rallies_to_search = {}
                    for rally_key, group in filtered_events.groupby(['match_id', 'set_number', 'rally_number']):
                        rallies_to_search[rally_key] = {
                            'events': group.to_dict('records'),
                            'indices': group.index.tolist()
                        }
                # else: use self._rallies_cache (already set above)
        
        # === Pre-cache player name -> id lookup for position filter ===
        _player_name_to_id = None
        has_position_filter = any(
            s.get('player_position') and s['player_position'] not in ['Any', None, '']
            for s in steps
        )
        if has_position_filter:
            _player_name_to_id = dict(zip(self.players['name'], self.players['id']))
        
        # === Główna pętla po rally ===
        for rally_id, rally_data in rallies_to_search.items():
            events_list = rally_data['events']
            rally_indices = rally_data['indices']
            n_events = len(events_list)
            
            if n_events < n_steps:
                continue
            
            # === Rally-level filters (sprawdzane RAZ per rally, nie per sliding window) ===
            if filters:
                # Team filter - check if any event in rally has this team (coarse check)
                filter_team = filters.get('team_name')
                if filter_team and filter_team not in ['Any', 'BothTeams']:
                    if not any(e['team_name'] == filter_team for e in events_list):
                        continue
                
                # Rotation Number Filter - dict lookup zamiast DataFrame filtering
                filter_rotation = filters.get('rotation_number')
                if filter_rotation and filter_rotation != 'Any':
                    rotation_rows = self._rotation_lookup.get(rally_id, [])
                    
                    if len(rotation_rows) > 0:
                        target_team = filters.get('team_name', 'Any')
                        
                        if target_team in ['Any', 'BothTeams']:
                            found_rotation = False
                            for rot_row in rotation_rows:
                                rot_num = self._get_rotation_number(rot_row)
                                if rot_num == int(filter_rotation):
                                    found_rotation = True
                                    break
                            if not found_rotation:
                                continue
                        else:
                            team_rot_rows = [r for r in rotation_rows if r.get('team_name') == target_team]
                            if len(team_rot_rows) > 0:
                                rot_num = self._get_rotation_number(team_rot_rows[0])
                                if rot_num != int(filter_rotation):
                                    continue
                            else:
                                continue
                    # If no rotation data at all, don't filter out (allow match)
            
            # Sliding window search
            for i in range(n_events - n_steps + 1):
                # Window-level team/player filters
                if filters:
                    window_events = events_list[i:i + n_steps]
                    
                    if filter_team and filter_team not in ['Any', 'BothTeams']:
                        if not any(e['team_name'] == filter_team for e in window_events):
                            continue
                        
                    filter_player = filters.get('player_name')
                    if filter_player and filter_player != 'Any':
                        if not any(e['player_name'] == filter_player for e in window_events):
                            continue
                
                match_found = True
                first_team = None  # Track team from FIRST event in sequence
                
                for k in range(n_steps):
                    event = events_list[i+k]
                    criteria = steps[k]
                    
                    # 1. Action Type
                    if 'action_type' in criteria and event['action_type'] != criteria['action_type']:
                        match_found = False; break
                        
                    # 2. Result
                    if 'result' in criteria:
                        ui_result = criteria['result']
                        db_result = str(event['result']) if event['result'] is not None else 'None'
                        
                        if ui_result and ui_result.upper() != 'ANY':
                            if db_result != ui_result:
                                match_found = False; break
                        
                    # 3. Description substring
                    if 'description' in criteria and criteria['description'] not in str(event['description']):
                         match_found = False; break
                         
                    # 4. Team logic - Compare with FIRST event, not previous
                    if 'team' in criteria:
                        if k == 0:
                            first_team = event['team_id']
                        else:
                            if criteria['team'] == 'same' and event['team_id'] != first_team:
                                match_found = False; break
                            if criteria['team'] == 'opponent' and event['team_id'] == first_team:
                                match_found = False; break
                    else:
                        if k == 0:
                            first_team = event['team_id']
                    
                    # 5. Player filter (per-step)
                    player_crit = criteria.get('player')
                    if player_crit and player_crit not in ['Any', None, '']:
                        if event.get('player_name') != player_crit:
                            match_found = False; break
                    
                    # 6. Player Position filter (per-step) - z dict lookup
                    position_crit = criteria.get('player_position')
                    if position_crit and position_crit not in ['Any', None, '']:
                        rotation_rows = self._rotation_lookup.get(rally_id, [])
                        
                        if len(rotation_rows) > 0:
                            event_player_name = event.get('player_name')
                            if event_player_name:
                                player_id = _player_name_to_id.get(event_player_name)
                                if player_id is not None:
                                    position_col = position_crit.lower()  # "P4" -> "p4"
                                    
                                    found_at_position = False
                                    for rot_row in rotation_rows:
                                        if rot_row.get(position_col) == player_id:
                                            found_at_position = True
                                            break
                                    
                                    if not found_at_position:
                                        match_found = False; break
                                else:
                                    match_found = False; break
                            else:
                                match_found = False; break
                
                if match_found:
                    # Found a match!
                    global_end_idx = rally_indices[i + n_steps - 1]
                    matched_team_id = events_list[i + n_steps - 1]['team_id']
                    
                    # Rally Outcome Filter - check how rally ends
                    if filters and filters.get('rally_outcome') and filters['rally_outcome'] != 'Any':
                        rally_end_found = False
                        target_outcome = filters['rally_outcome']
                        
                        ending_events = []
                        for end_event in events_list:
                            if end_event['result'] in ['POINT', 'ERROR']:
                                ending_events.append(f"{end_event['action_type']}:{end_event['result']}")
                        
                        if target_outcome in ending_events:
                            rally_end_found = True
                        
                        if not rally_end_found:
                            continue
                    
                    # Rally Last Team Filter
                    if filters and filters.get('rally_last_team') and filters['rally_last_team'] != 'Any':
                        last_ending_event = None
                        for end_event in events_list:
                            if end_event['result'] in ['POINT', 'ERROR'] and end_event['action_type'] != 'POINT_SCORED':
                                last_ending_event = end_event
                        
                        if last_ending_event:
                            sequence_team_id = events_list[i]['team_id']
                            last_event_team_id = last_ending_event['team_id']
                            last_event_team_name = last_ending_event['team_name']
                            
                            if filters['rally_last_team'] == 'SequenceTeam':
                                if last_event_team_id != sequence_team_id:
                                    continue
                            elif filters['rally_last_team'] == 'FilteredTeam':
                                filtered_team = filters.get('team_name', 'Any')
                                if filtered_team not in ['Any', 'BothTeams']:
                                    if last_event_team_name != filtered_team:
                                        continue
                            elif filters['rally_last_team'] == 'Opponent':
                                if last_event_team_id == sequence_team_id:
                                    continue
                    
                    matches.append((rally_id, global_end_idx, matched_team_id))
        
        return matches

    def analyze_next_event(self, matches):
        """
        Analizuje co dzieje się bezpośrednio po zakończeniu sekwencji.
        
        Dla każdego dopasowania sprawdza następne wydarzenie
        i oblicza statystyki najczęstszych akcji i wyników.
        
        Argumenty:
            matches (list): Lista dopasowań z find_sequence()
            
        Wyświetla:
            - Top 5 najczęstszych następnych akcji
            - Top 5 najczęstszych wyników
        """
        if not matches:
            print("No matches to analyze.")
            return

        print(f"\n--- Next Event Analysis (Based on {len(matches)} occurrences) ---")
        
        next_actions = []
        outcomes = []
        
        for rally_key, end_idx, _ in matches:
            # Check if there is a next event
            if end_idx + 1 < len(self.events):
                next_ev = self.events.iloc[end_idx + 1]
                
                # Verify it belongs to same rally
                if (next_ev['match_id'], next_ev['set_number'], next_ev['rally_number']) == rally_key:
                    next_actions.append(next_ev['action_type'])
                    
                    # Capture result if interesting
                    res = str(next_ev['result'])
                    if res != 'None' and res != 'nan':
                        outcomes.append(f"{next_ev['action_type']} -> {res}")
                    else:
                        outcomes.append(f"{next_ev['action_type']}")
                else:
                    next_actions.append("END_OF_RALLY")
                    outcomes.append("END_OF_RALLY")
            else:
                next_actions.append("END_OF_DATA")
                outcomes.append("END_OF_DATA")

        # Stats
        from collections import Counter
        action_counts = Counter(next_actions)
        print("Top 5 Next Actions:")
        for act, count in action_counts.most_common(5):
            print(f"  {act}: {count} ({count/len(matches)*100:.1f}%)")
            
        print("\nTop 5 Outcomes:")
        outcome_counts = Counter(outcomes)
        for out, count in outcome_counts.most_common(5):
            print(f"  {out}: {count} ({count/len(matches)*100:.1f}%)")

    def analyze_rally_winner(self, matches):
        """
        Analizuje kto wygrywa akcję (rally) po sekwencji.
        
        Dla każdego dopasowania sprawdza jak kończy się akcja
        i czy drużyna wykonująca ostatni krok sekwencji wygrała.
        
        Argumenty:
            matches (list): Lista dopasowań z find_sequence()
            
        Wyświetla:
            - Liczbę i procent wygranych
            - Liczbę i procent przegranych
        """
        if not matches: return

        print(f"\n--- Rally Winner Analysis ---")
        
        wins = 0
        losses = 0
        unknown = 0
        
        for rally_key, end_idx, _ in matches:
            # Determine active team at end of sequence
            seq_end_ev = self.events.loc[end_idx]
            active_team = seq_end_ev['team_id']
            
            found_result = False
            for k in range(end_idx, len(self.events)):
                ev = self.events.iloc[k]
                if (ev['match_id'], ev['set_number'], ev['rally_number']) != rally_key:
                    break # End of rally without finding result?
                
                res = str(ev['result'])
                if res in ['POINT', 'ERROR']:
                    found_result = True
                    
                    winner = None
                    if res == 'POINT':
                        winner = ev['team_id']
                    elif res == 'ERROR':
                        if ev['team_id'] == active_team:
                            winner = 'OPPONENT'
                        else:
                            winner = active_team
                    
                    if winner == 'OPPONENT':
                        losses += 1
                    elif winner == active_team:
                        wins += 1
                    else:
                        if winner is not None and winner != active_team:
                             losses += 1
                        else:
                             unknown += 1
                    break
            
            if not found_result:
                unknown += 1

        total = wins + losses
        if total > 0:
            print(f"Win Probability for Active Team (Team of last step):")
            print(f"  Wins: {wins} ({wins/total*100:.1f}%)")
            print(f"  Losses: {losses} ({losses/total*100:.1f}%)")
        else:
            print("Could not determine rally results.")
