"""
Narzędzia do analizy wydarzeń siatkarskich (rally).
Obsługuje typowe wzorce: dopasowywanie sekwencji, wykrywanie zwycięzcy, obsługa podzielonych wierszy.

Ten moduł zapewnia funkcje do:
- Dopasowania sekwencji wydarzeń (np. Serwis -> Przyjęcie -> Atak)
- Określania kto wygrał daną akcję (rally)
- Obsługi przypadków gdy jeden atak jest podzielony na dwa wiersze w HTML
"""
import pandas as pd


def find_rally_winner(rally_events):
    """
    Określa zwycięzcę danej akcji (rally).
    
    W siatkówce akcja kończy się gdy:
    - Jedna drużyna zdobywa punkt (result='POINT')
    - Jedna drużyna popełnia błąd (result='ERROR') - punkt dla przeciwnika
    
    Argumenty:
        rally_events: DataFrame lub lista wydarzeń w jednej akcji
        
    Zwraca:
        Krotka (team_id_zwycięzcy, typ_zakończenia) lub (None, None) jeśli nieokreślone
        
    Przykład:
        >>> events = [
        ...     {'team_id': 1, 'action_type': 'SERVE', 'result': None},
        ...     {'team_id': 2, 'action_type': 'RECEPTION', 'result': 'PERFECT'},
        ...     {'team_id': 2, 'action_type': 'ATTACK', 'result': 'POINT'}
        ... ]
        >>> find_rally_winner(events)
        (2, 'POINT')  # Drużyna 2 wygrała punktem z ataku
    """
    # Konwersja DataFrame na listę słowników dla jednolitej obsługi
    if isinstance(rally_events, pd.DataFrame):
        events = rally_events.to_dict('records')
    else:
        events = list(rally_events)
    
    # Szukamy od końca - ostatnie wydarzenie z wynikiem określa zwycięzcę
    for ev in reversed(events):
        result = str(ev.get('result', ''))
        
        if result == 'POINT':
            # Drużyna wykonująca akcję POINT zdobywa punkt
            return ev['team_id'], 'POINT'
        
        elif result == 'ERROR':
            # Drużyna popełniająca ERROR traci punkt - szukamy przeciwnika
            # Znajdujemy wszystkie drużyny w tej akcji
            teams = set(e['team_id'] for e in events if e['team_id'])
            # Zwycięzcą jest ta INNA drużyna
            for t in teams:
                if t != ev['team_id']:
                    return t, 'ERROR'
    
    # Nie znaleziono jednoznacznego zwycięzcy
    return None, None


def match_sequence(events_list, criteria_list):
    """
    Sprawdza czy sekwencja kryteriów pasuje do wydarzeń zaczynając od events_list[0].
    
    Ta funkcja jest sercem Sequence Explorer - pozwala wyszukiwać wzorce
    jak "Serwis -> Negatywne przyjęcie -> Atak -> Zablokowany".
    
    Argumenty:
        events_list: Lista słowników z wydarzeniami
        criteria_list: Lista słowników z kryteriami do dopasowania
            Każdy słownik może zawierać:
            - action_type: Typ akcji (SERVE, RECEPTION, ATTACK, etc.)
            - result: Wynik (POINT, ERROR, PERFECT, etc.)
            - team: 'same' (ta sama drużyna) lub 'opponent' (przeciwnik)
            - player: Nazwa zawodnika
            - description: Substring do wyszukania w opisie
        
    Zwraca:
        True jeśli sekwencja pasuje, False w przeciwnym razie
        
    Przykład:
        >>> events = [
        ...     {'action_type': 'SERVE', 'result': None, 'team_id': 1},
        ...     {'action_type': 'RECEPTION', 'result': 'NEGATIVE', 'team_id': 2}
        ... ]
        >>> criteria = [
        ...     {'action_type': 'SERVE'},
        ...     {'action_type': 'RECEPTION', 'result': 'NEGATIVE', 'team': 'opponent'}
        ... ]
        >>> match_sequence(events, criteria)
        True
    """
    # Nie można dopasować jeśli mamy za mało wydarzeń
    if len(events_list) < len(criteria_list):
        return False
    
    prev_team = None  # Śledzimy drużynę poprzedniego kroku dla filtra 'same'/'opponent'
    
    # Sprawdzamy każde kryterium po kolei
    for k, criteria in enumerate(criteria_list):
        event = events_list[k]
        
        # ========== 1. Sprawdzenie typu akcji ==========
        if criteria.get('action_type') and event['action_type'] != criteria['action_type']:
            return False
        
        # ========== 2. Sprawdzenie wyniku ==========
        result_crit = criteria.get('result')
        # Ignorujemy 'Any', None, '' - oznaczają brak filtra
        if result_crit and result_crit not in ['Any', 'None', None, '']:
            if str(event.get('result')) != result_crit:
                return False
        
        # ========== 3. Sprawdzenie opisu (substring) ==========
        if criteria.get('description') and criteria['description'] not in str(event.get('description', '')):
            return False
        
        # ========== 4. Sprawdzenie zawodnika ==========
        player_crit = criteria.get('player')
        if player_crit and player_crit not in ['Any', None, '']:
            if event.get('player_name') != player_crit:
                return False
        
        # ========== 5. Sprawdzenie relacji drużyny (od kroku 2) ==========
        if k > 0 and criteria.get('team'):
            if criteria['team'] == 'same' and event['team_id'] != prev_team:
                # Oczekiwaliśmy tej samej drużyny, a jest inna
                return False
            if criteria['team'] == 'opponent' and event['team_id'] == prev_team:
                # Oczekiwaliśmy przeciwnika, a jest ta sama drużyna
                return False
        
        # Zapamiętujemy drużynę tego kroku dla następnego
        prev_team = event['team_id']
    
    # Wszystkie kryteria spełnione!
    return True


def find_sequences(events_df, criteria_list):
    """
    Znajduje wszystkie wystąpienia wzorca sekwencji w DataFrame wydarzeń.
    
    Iteruje przez wszystkie akcje (rally) i szuka dopasowań.
    
    Argumenty:
        events_df: Pełny DataFrame z wydarzeniami (z load_events())
        criteria_list: Lista kryteriów (jak w match_sequence)
        
    Zwraca:
        Lista krotek (rally_key, end_index) dla każdego dopasowania
        - rally_key: Krotka (match_id, set_number, rally_number)
        - end_index: Indeks ostatniego pasującego wydarzenia w DataFrame
        
    Przykład:
        >>> criteria = [
        ...     {'action_type': 'SERVE'},
        ...     {'action_type': 'RECEPTION', 'result': 'PERFECT'}
        ... ]
        >>> matches = find_sequences(events_df, criteria)
        >>> print(f"Znaleziono {len(matches)} sekwencji Serwis -> Perfekcyjne przyjęcie")
    """
    matches = []
    
    # Grupujemy wydarzenia po akcjach (rally)
    rallies = events_df.groupby(['match_id', 'set_number', 'rally_number'])
    
    for rally_key, group in rallies:
        events_list = group.to_dict('records')
        n_events = len(events_list)
        n_steps = len(criteria_list)
        
        # Pomijamy akcje krótsze niż szukana sekwencja
        if n_events < n_steps:
            continue
        
        # Przesuwamy "okno" przez wydarzenia i szukamy dopasowania
        for i in range(n_events - n_steps + 1):
            if match_sequence(events_list[i:], criteria_list):
                # Znaleziono dopasowanie! Zapisujemy globalny indeks końca
                global_end_idx = group.index[i + n_steps - 1]
                matches.append((rally_key, global_end_idx))
    
    return matches


def handle_split_attack(events_df, attack_idx):
    """
    Obsługuje typowy wzorzec "podzielonego ataku" w HTML widgetu.
    
    W danych z plusliga.pl często ATAK jest zapisany jako dwa wiersze:
    1. Wiersz z 'Atak' (bez wyniku)
    2. Wiersz z 'Atak zdobywa punkt' (result='POINT')
    
    Ta funkcja sprawdza następny wiersz i zwraca faktyczny wynik ataku.
    
    Argumenty:
        events_df: Pełny DataFrame z wydarzeniami
        attack_idx: Indeks wydarzenia ataku do sprawdzenia
        
    Zwraca:
        Faktyczny wynik: 'POINT', 'ERROR', 'BLOCKED' lub 'CONTINUE' (gra dalej)
        
    Przykład:
        Załóżmy, że mamy w HTML:
        - Wiersz 1: "Atak" (result=None)
        - Wiersz 2: "Atak zdobywa punkt" (result='POINT')
        
        >>> handle_split_attack(events_df, idx_wiersz_1)
        'POINT'  # Poprawnie rozpoznaje punkt mimo braku wyniku w pierwszym wierszu
    """
    attack = events_df.loc[attack_idx]
    result = str(attack.get('result', ''))
    
    # Jeśli wynik jest już określony, zwracamy go
    if result in ['POINT', 'ERROR', 'BLOCKED']:
        return result
    
    # Sprawdzamy następny wiersz - może to być "split" atak z punktem
    if attack_idx + 1 < len(events_df):
        next_ev = events_df.iloc[attack_idx + 1]
        
        # Musi być w tej samej akcji (rally), tego samego typu, tej samej drużyny
        if (next_ev['match_id'] == attack['match_id'] and
            next_ev['rally_number'] == attack['rally_number'] and
            next_ev['action_type'] == 'ATTACK' and
            next_ev['team_id'] == attack['team_id'] and
            str(next_ev['result']) == 'POINT'):
            return 'POINT'  # To był podzielony atak zakończony punktem
    
    # Brak jednoznacznego zakończenia - gra toczy się dalej
    return 'CONTINUE'
