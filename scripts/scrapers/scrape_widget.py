"""
Parser widgetów meczowych z plusliga.pl (VolleyStation Widget).

Ten skrypt:
1. Parsuje HTML z widgetu play-by-play (ze strony meczu lub zrzutu JSON)
2. Wyodrębnia wydarzenia: serwisy, przyjęcia, ataki, bloki, zmiany, libero
3. Mapuje zawodników i drużyny na ID z bazy danych
4. Zapisuje wydarzenia do tabeli `events`

Kluczowe funkcje:
- parse_soup(): Główna funkcja parsująca HTML -> lista wydarzeń
- save_to_db(): Zapisuje sparsowane wydarzenia do bazy danych
- parse_rally(): Parsuje pojedynczą akcję (rally)

Struktura HTML widgetu:
    vsw-event-new-play-by-play          # Kontener na jedno zdarzenie
        vsw-rally-new-play-by-play       # Akcja (rally) z wieloma wierszami
            vsw-row-new-play-by-play     # Pojedyncze zdarzenie (serwis, atak, etc.)
        vsw-substitution-new-play-by-play # Zmiana zawodnika
        vsw-libero-new-play-by-play      # Wejście/wyjście libero
"""
import bs4          # BeautifulSoup do parsowania HTML
import sqlite3
import sys
import json
import os
import re

# =============================================================================
# KONFIGURACJA ŚCIEŻEK IMPORTÓW
# =============================================================================
# Dodajemy katalogi nadrzędne do ścieżki Python aby móc importować
# pakiety volley i player_utils
current_dir = os.path.dirname(os.path.abspath(__file__))  # scripts/scrapers/
parent_dir = os.path.dirname(current_dir)                  # scripts/
root_dir = os.path.dirname(parent_dir)                     # scratch/ (root projektu)
sys.path.insert(0, parent_dir)
sys.path.insert(0, root_dir)

# Importy lokalne
from player_utils import find_player_id     # Wyszukiwanie ID zawodnika po nazwie
from volley.parsing import map_action       # Mapowanie opisu -> (action_type, result)
from volley import db as volley_db          # Narzędzia bazodanowe

# =============================================================================
# KONFIGURACJA
# =============================================================================
DB_PATH = volley_db.DEFAULT_DB_PATH         # Ścieżka do bazy danych
HTML_FILE = 'VolleyStationWidget.html'      # Domyślny plik HTML do parsowania


def get_db_connection():
    """Zwraca połączenie z bazą danych z Row factory."""
    return volley_db.get_connection(DB_PATH)

def remove_polish_chars(text):
    """
    Zamienia WSZYSTKIE europejskie znaki diakrytyczne na ich ASCII odpowiedniki.
    
    Obsługuje znaki z wielu języków:
    - Polskie: ą, ć, ę, ł, ń, ó, ś, ź, ż
    - Czeskie/Słowackie: č, ř, š, ž, ť, ď, ě
    - Chorwackie/Serbskie: č, ć, đ, š, ž
    - Rumuńskie: ă, â, î, ș, ț
    - Fińskie/Niemieckie: ä, ö, ü
    - I inne...
    
    Przykład:
        >>> remove_polish_chars("Łukasz Kączmarek")
        'Lukasz Kaczmarek'
        >>> remove_polish_chars("K. Čebulj")
        'K. Cebulj'
    """
    import unicodedata
    
    if not text:
        return text
    
    # Specjalne mapowania dla znaków, które unicodedata nie obsługuje dobrze
    special_replacements = {
        'ł': 'l', 'Ł': 'L',  # Polish L
        'đ': 'd', 'Đ': 'D',  # Croatian D
        'ø': 'o', 'Ø': 'O',  # Danish O
        'ß': 'ss',  # German sharp S
    }
    
    for char, replacement in special_replacements.items():
        text = text.replace(char, replacement)
    
    # Użyj NFD normalization aby rozdzielić znaki na bazę + combining marks
    # np. "č" -> "c" + combining caron
    # Potem usuń combining marks (wszystko w kategorii Mn - Mark, Nonspacing)
    normalized = unicodedata.normalize('NFD', text)
    ascii_text = ''.join(
        char for char in normalized 
        if unicodedata.category(char) != 'Mn'  # Remove combining marks
    )
    
    return ascii_text

def normalize_name(name):
    """
    Normalizuje nazwę do formatu 'F. Nazwisko' (ze spacją po kropce).
    
    Widget czasami zwraca nazwy bez spacji: "M.Kania" -> "M. Kania"
    Ta funkcja zapewnia konsystentny format dla porównań.
    
    Przykład:
        >>> normalize_name("M.Kania")
        'M. Kania'
    """
    if not name:
        return name
    # Regex: dodaj spację między literą z kropką a kolejną wielką literą
    return re.sub(r'([A-Z])\.([A-Z])', r'\1. \2', name)


# =============================================================================
# KOREKCJA NAZW ZAWODNIKÓW
# =============================================================================
# Słownik korekcji dla nazw zawodników, które mają różne warianty w źródłach.
# Format: nazwa_z_widgetu -> poprawna_nazwa_w_bazie
NAME_CORRECTIONS = {
    'A. Rohozhyn': 'A. Rohozyn',  # Alternatywna transliteracja z cyrylicy
    'Krzysiek': 'B. Krzysiek',    # Brak inicjału imienia
}


def correct_player_name(name):
    """
    Koryguje znane warianty nazw zawodników.
    
    Widget może zwracać nazwy z alternatywną transliteracją (np. z cyrylicy)
    lub z brakującymi inicjałami. Ta funkcja normalizuje te przypadki.
    
    Przykład:
        >>> correct_player_name("A. Rohozhyn")
        'A. Rohozyn'
    """
    if not name:
        return name
    return NAME_CORRECTIONS.get(name, name)


# UWAGA: map_action() jest teraz importowana z volley.parsing
# To jest JEDYNE źródło prawdy dla klasyfikacji akcji

def extract_court_side(element):
    """
    Wyodrębnia surową stronę boiska ('left' lub 'right') z klas CSS elementu.
    
    Widget plusliga.pl używa klasy CSS 'right' do oznaczenia wydarzeń
    drużyny po prawej stronie ekranu. Domyślnie (bez klasy) = lewa strona.
    
    UWAGA: Ta funkcja NIE określa która drużyna jest po której stronie!
    Strony zmieniają się między setami (set 1: gospodarze=lewo, set 2: gospodarze=prawo).
    
    Argumenty:
        element: Element BeautifulSoup (np. vsw-row-new-play-by-play)
        
    Zwraca:
        'left' lub 'right'
    """
    classes = []
    
    # 1. Sprawdź klasy samego elementu
    if element:
        elem_classes = element.get('class', [])
        if isinstance(elem_classes, str):
            elem_classes = elem_classes.split()
        classes.extend(elem_classes)
    
    # 2. Sprawdź klasy rodzica vsw-row-new-play-by-play
    if element:
        parent_vsw_row = element.find_parent('vsw-row-new-play-by-play')
        if parent_vsw_row:
            parent_classes = parent_vsw_row.get('class', [])
            if isinstance(parent_classes, str):
                parent_classes = parent_classes.split()
            classes.extend(parent_classes)
        
        # 3. Sprawdź div z klasą play-row-wrap (kontener wiersza)
        parent_wrap = element.find_parent(class_='play-row-wrap')
        if parent_wrap:
            wrap_classes = parent_wrap.get('class', [])
            if isinstance(wrap_classes, str):
                wrap_classes = wrap_classes.split()
            classes.extend(wrap_classes)
    
    # Jeśli którakolwiek z klas to 'right' -> prawa strona, inaczej lewa
    return 'right' if 'right' in classes else 'left'

def parse_match_header(soup):
    try:
        teams = soup.select('div.top-bar-play-by-play div.team-name div.name-long')
        if len(teams) >= 2:
            home_team = remove_polish_chars(teams[0].get_text(strip=True))
            away_team = remove_polish_chars(teams[1].get_text(strip=True))
        else:
            home_team = "Unknown Home"
            away_team = "Unknown Away"

        score_element = soup.select_one('div.top-bar-play-by-play div.score div.value span')
        match_score = score_element.get_text(strip=True) if score_element else "0-0"
        
        try:
            home_score_final, away_score_final = map(int, match_score.split('-'))
        except ValueError:
            home_score_final, away_score_final = 0, 0
            
        return home_team, away_team, home_score_final, away_score_final
    except Exception as e:
        print(f"Blad podczas parsowania naglowka meczu: {e}")
        return None, None, 0, 0

def parse_lineups(soup):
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
                    home_players[num_elem.get_text(strip=True)] = normalize_name(remove_polish_chars(name_elem.get_text(strip=True)))
            
            for p in cols[1].select('.player-row'):
                num_elem = p.select_one('.badge-number')
                name_elem = p.select_one('.player-name')
                if num_elem and name_elem:
                    away_players[num_elem.get_text(strip=True)] = normalize_name(remove_polish_chars(name_elem.get_text(strip=True)))
            
            print(f"Zmapowano zawodnikow: Home={len(home_players)}, Away={len(away_players)}")
    return home_players, away_players

def parse_court_sides(soup, home_team, away_team, set_number):
    """
    Determine which team is on LEFT vs RIGHT for this set.
    Teams switch sides after each set!
    
    - Odd sets (1, 3, 5): sides as in coin-toss (or default: home=left, away=right)
    - Even sets (2, 4): sides REVERSED
    
    Returns: ('home' or 'away') indicating which team is on the RIGHT side of the widget.
    """
    # Default assumption: in odd sets, home team is on LEFT, away on RIGHT
    # This is based on the match header order (first = home = left, second = away = right)
    
    # Odd sets: right = away
    # Even sets: right = home (reversed)
    
    if set_number % 2 == 1:  # Odd set (1, 3, 5)
        right_side = 'away'
    else:  # Even set (2, 4)
        right_side = 'home'
    
    print(f"  Set {set_number} strony: {'odd' if set_number % 2 == 1 else 'even'} set -> right = {right_side}")
    return right_side

def parse_libero_replacement(wrapper, context):
    events = []
    liberos = wrapper.find_all('vsw-libero-new-play-by-play')
    # Reverse to process chronological (if HTML is Newest-Top)
    liberos.reverse()
    
    for libero in liberos:
        player_items = libero.select('.player-item')
        if len(player_items) >= 2:
            p1_name = correct_player_name(normalize_name(remove_polish_chars(player_items[0].select_one('.title').get_text(strip=True))))
            p2_name = correct_player_name(normalize_name(remove_polish_chars(player_items[1].select_one('.title').get_text(strip=True))))
            
            context['set_event_counter'] += 1
            
            # Extract raw court side (left/right) - no team interpretation
            court_side = extract_court_side(libero)

            event = {
                'set_number': context['current_set_number'],
                'rally_number': context['rally_counter'],
                'event_number_in_rally': 0,
                'event_number_in_set': context['set_event_counter'],
                'set_score_home': context['last_score_home'],
                'set_score_away': context['last_score_away'],
                'player_full_name': p2_name, 
                'player_number': None,
                'player_out_full_name': p1_name, 
                'player_out_number': None,
                'action_description': "Libero Replacement",
                'action_type': "LIBERO_REPLACEMENT",
                'result': None,
                'court_side': court_side
            }
            events.append(event)
    return events

def parse_substitution(wrapper, context):
    events = []
    sub = wrapper.find('vsw-substitution-new-play-by-play')
    if sub:
        # Extract raw court side from header
        header = sub.find('vsw-header-new-play-by-play')
        court_side = 'left'  # default
        
        if header:
            header_row = header.find('vsw-row-new-play-by-play')
            if header_row:
                court_side = extract_court_side(header_row)
        
        double_row = sub.find('vsw-double-row-new-play-by-play')
        if double_row:
            sub_rows = double_row.select('.double-row-sub')
            # Reverse sub rows as well
            sub_rows.reverse()
            
            for sub_row in sub_rows:
                names = [correct_player_name(normalize_name(remove_polish_chars(n.get_text(strip=True)))) for n in sub_row.select('.heading-text')]
                numbers = [n.get_text(strip=True) for n in sub_row.select('.shirt-number')]
                
                if len(names) >= 2:
                    name_out = names[0]
                    name_in = names[1]
                    num_out = numbers[0] if len(numbers) >= 1 else None
                    num_in = numbers[1] if len(numbers) >= 2 else None
                    
                    context['set_event_counter'] += 1
                    
                    event = {
                        'set_number': context['current_set_number'],
                        'rally_number': context['rally_counter'],
                        'event_number_in_rally': 0,
                        'event_number_in_set': context['set_event_counter'],
                        'set_score_home': context['last_score_home'],
                        'set_score_away': context['last_score_away'],
                        'player_full_name': name_in,
                        'player_number': num_in,
                        'player_out_full_name': name_out,
                        'player_out_number': num_out,
                        'action_description': "Substitution",
                        'action_type': "SUBSTITUTION",
                        'result': None,
                        'court_side': court_side
                    }
                    events.append(event)
    return events

def parse_video_challenge(wrapper, context):
    """Parse video challenge events"""
    events = []
    challenge_div = wrapper.find(class_='video-challenge-play-by-play')
    
    if challenge_div:
        context['set_event_counter'] += 1
        
        # Extract team name from heading-text
        heading = challenge_div.select_one('.heading-text')
        team_name = heading.get_text(strip=True) if heading else "Unknown"
        team_name = normalize_name(remove_polish_chars(team_name))
        
        # Extract result from actions div
        actions_div = challenge_div.select_one('.actions .text')
        result_text = actions_div.get_text(strip=True) if actions_div else ""
        
        # Determine result:
        # - "Drużyna ma rację" = challenging team was right
        # - "Fair play" = other team admitted, challenging team was right
        result_lower = result_text.lower()
        if "ma rację" in result_lower or "ma racje" in result_lower or "fair play" in result_lower:
            result = "TEAM_RIGHT"
        else:
            result = "TEAM_WRONG"
        
        # Extract court side
        row = challenge_div.find('vsw-row-new-play-by-play')
        court_side = extract_court_side(row) if row else 'left'
        
        event = {
            'set_number': context['current_set_number'],
            'rally_number': context['rally_counter'],
            'event_number_in_rally': 0,
            'event_number_in_set': context['set_event_counter'],
            'set_score_home': context['last_score_home'],
            'set_score_away': context['last_score_away'],
            'player_full_name': None,
            'player_number': None,
            'player_out_full_name': None,
            'player_out_number': None,
            'action_description': f"Video Challenge - {team_name}",
            'action_type': "VIDEO_CHALLENGE",
            'result': result,
            'court_side': court_side,
            'club': team_name
        }
        events.append(event)
    
    return events


def parse_rally(wrapper, context):
    events = []
    rally = wrapper.find('vsw-rally-new-play-by-play')
    if rally:
        context['rally_counter'] += 1
        rally_event_counter = 0
        
        header = rally.find('vsw-header-new-play-by-play')
        current_set_score_home = context['last_score_home']
        current_set_score_away = context['last_score_away']
        
        if header:
            scores = header.select('.point-container-text')
            if len(scores) >= 2:
                try:
                    current_set_score_home = int(scores[0].get_text(strip=True))
                    current_set_score_away = int(scores[1].get_text(strip=True))
                except ValueError: pass
        
        rows = rally.find_all('vsw-row-new-play-by-play')
        
        deferred_point_events = []

        for i, row in enumerate(rows):
            # Check if row is in header, but allow if it is "Zdobywa punkt"
            is_header_point = False
            if row.find_parent('vsw-header-new-play-by-play'):
                desc_div = row.select_one('.description')
                if desc_div and 'zdobywa punkt' in desc_div.get_text(strip=True).lower():
                    is_header_point = True
                else:
                    continue

            description_div = row.select_one('.description')
            desc_text = description_div.get_text(strip=True) if description_div else ""
            desc_text = " ".join(desc_text.split())
            
            # Extract Player Info
            heading_div = row.select_one('.heading-text')
            player_name_raw = heading_div.get_text(strip=True) if heading_div else "Unknown"
            player_name = correct_player_name(normalize_name(remove_polish_chars(player_name_raw)))
            
            shirt_div = row.select_one('.shirt-number')
            shirt_number = shirt_div.get_text(strip=True) if shirt_div else None
            
            # Extract raw court side (left/right) - no team interpretation
            court_side = extract_court_side(row)
            
            # Map Action
            action_type, result = map_action(desc_text)
            
            # Special handling for "Zdobywa punkt"
            scoring_team_name = None
            if 'zdobywa punkt' in desc_text.lower():
                result = 'POINT'
                # If it's a "Zdobywa punkt" row, the heading-text is the TEAM NAME, not a player
                if not shirt_number:
                    # Save the team name before clearing player_name
                    scoring_team_name = player_name
                    player_name = None  # It's a team event
            
            rally_event_counter += 1
            context['set_event_counter'] += 1
            
            event = {
                'set_number': context['current_set_number'],
                'rally_number': context['rally_counter'],
                'event_number_in_rally': rally_event_counter,
                'event_number_in_set': context['set_event_counter'],
                'set_score_home': current_set_score_home,
                'set_score_away': current_set_score_away,
                'player_full_name': player_name,
                'player_number': shirt_number,
                'player_out_full_name': None,
                'player_out_number': None,
                'action_description': remove_polish_chars(desc_text),
                'action_type': action_type if action_type else "UNKNOWN",
                'result': result,
                'court_side': court_side,
                'scoring_team_name': scoring_team_name  # For POINT_SCORED: the team that scored
            }
            
            if is_header_point:
                deferred_point_events.append(event)
            else:
                events.append(event)
        
        # Append deferred point events at the end
        events.extend(deferred_point_events)
        
        # Recalculate event_number_in_rally
        for i, ev in enumerate(events):
            ev['event_number_in_rally'] = i + 1
        
        # Update context scores
        context['last_score_home'] = current_set_score_home
        context['last_score_away'] = current_set_score_away
        
    return events

def parse_soup(soup, set_number=None):
    # 1. Match Info
    home_team, away_team, home_score, away_score = parse_match_header(soup)
    if not home_team: return None, None
    
    if set_number is None:
        current_set_number = home_score + away_score + 1
    else:
        current_set_number = set_number
        
    match_info = {
        'home_team': home_team,
        'away_team': away_team,
        'home_score': home_score,
        'away_score': away_score,
        'current_set': current_set_number
    }
    
    # 2. Lineups (still useful for player lookup later)
    home_players, away_players = parse_lineups(soup)
    
    # 3. Events
    events = []
    
    # Context object to share state between parsers
    context = {
        'current_set_number': current_set_number,
        'rally_counter': 0,
        'set_event_counter': 0,
        'last_score_home': 0,
        'last_score_away': 0,
        'home_players': home_players,
        'away_players': away_players,
        'home_team': home_team,
        'away_team': away_team
    }
    
    event_wrappers = soup.find_all('vsw-event-new-play-by-play')
    print(f"Parsowanie setu {current_set_number}, znaleziono {len(event_wrappers)} blokow zdarzen.")
    event_wrappers.reverse()
    
    last_libero_event = None

    for wrapper in event_wrappers:
        # Check if this is a video challenge event
        video_challenge = wrapper.find(class_='video-challenge-play-by-play')
        if video_challenge:
            # Parse VIDEO_CHALLENGE event
            challenge_events = parse_video_challenge(wrapper, context)
            events.extend(challenge_events)
            continue
        
        # Parse all types
        libero_events = parse_libero_replacement(wrapper, context)
        rally_events = parse_rally(wrapper, context)
        sub_events = parse_substitution(wrapper, context)
        
        # IMPORTANT: Process Rally Events FIRST (they happen before libero changes chronologically)
        if rally_events:
            events.extend(rally_events)
        
        # Process Libero Events AFTER rally
        for lev in libero_events:
            is_reversal = False
            if last_libero_event:
                # Check if this event reverses the last one: A->B followed by B->A
                if (last_libero_event['player_full_name'] == lev['player_out_full_name'] and 
                    last_libero_event['player_out_full_name'] == lev['player_full_name'] and
                    last_libero_event['court_side'] == lev['court_side']):
                    is_reversal = True
            
            events.append(lev)
            last_libero_event = lev
        
        # Process Substitution Events
        if sub_events:
            events.extend(sub_events)

    # Recalculate event_number_in_set to ensure strict chronology
    for i, ev in enumerate(events):
        ev['event_number_in_set'] = i + 1

    return match_info, events

def parse_html(file_path):
    if not os.path.exists(file_path):
        print(f"Blad: Plik {file_path} nie istnieje.")
        return None, None

    soup = None
    for encoding in ['utf-8', 'cp1250', 'latin2']:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                soup = bs4.BeautifulSoup(f, 'html.parser')
            print(f"Successfully read HTML with encoding: {encoding}")
            break
        except UnicodeDecodeError:
            continue
            
    if soup is None:
        print("Failed to decode HTML with standard encodings, falling back to utf-8 with replace.")
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            soup = bs4.BeautifulSoup(f, 'html.parser')
    
    return parse_soup(soup)

def save_to_db(match_info, events, match_id=None):
    # Ensure court_side column exists
    volley_db.ensure_court_side_column()
    
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # First, get match info including season
        match_external_id = None
        match_season = None
        
        if match_id:
            cursor.execute("SELECT match_id, match_url_id, season FROM matches WHERE match_id = ?", (match_id,))
            row = cursor.fetchone()
            if row:
                match_external_id = row['match_url_id']
                match_season = row['season']
            else:
                print(f"Warning: Match ID {match_id} not found. Falling back to lookup.")
                match_id = None
        
        def get_or_create_team(name):
            """Find team by (name, season) pair - respects per-season team entries."""
            if match_season:
                cursor.execute("SELECT team_id FROM teams WHERE name = ? AND season = ?", (name, match_season))
                row = cursor.fetchone()
                if row: return row['team_id']
            
            cursor.execute("SELECT team_id FROM teams WHERE name = ? ORDER BY team_id DESC", (name,))
            row = cursor.fetchone()
            if row: return row['team_id']
            
            cursor.execute("INSERT INTO teams (name, season) VALUES (?, ?)", (name, match_season))
            return cursor.lastrowid

        home_team_id = get_or_create_team(match_info['home_team'])
        away_team_id = get_or_create_team(match_info['away_team'])

        if not match_id:
            cursor.execute("""
                SELECT * FROM matches 
                WHERE (home_team_id=? AND away_team_id=?) 
                   OR (home_team_id=? AND away_team_id=?)
            """, (home_team_id, away_team_id, away_team_id, home_team_id))
            
            candidates = cursor.fetchall()
            match_row = None
            
            if candidates:
                best_candidate = candidates[0]
                for cand in candidates:
                    if cand['status'] in ['FINISHED', 'LIVE']:
                        best_candidate = cand
                        break
                match_row = best_candidate

            if match_row:
                match_id = match_row['match_id']
                match_external_id = match_row['match_url_id']
                match_season = match_row['season']
                print(f"Znaleziono pasujacy mecz ID: {match_id} (Status: {match_row['status']})")
            else:
                cursor.execute("""
                    INSERT INTO matches (home_team_id, away_team_id, result_home, result_away, status, date)
                    VALUES (?, ?, ?, ?, 'FINISHED', CURRENT_TIMESTAMP)
                """, (home_team_id, away_team_id, match_info['home_score'], match_info['away_score']))
                match_id = cursor.lastrowid
                print(f"Utworzono nowy mecz ID: {match_id}")

        # Delete old data for this match to avoid duplicates
        cursor.execute("DELETE FROM events WHERE match_id = ?", (match_id,))
        cursor.execute("DELETE FROM simple_rotations WHERE match_id = ?", (match_id,))
        print(f"Zaktualizowano mecz ID: {match_id} (usunieto stare zdarzenia i rotacje, zachowano lineups)")

        for i, ev in enumerate(events):
            player_id = None
            player_in_id = None
            player_out_id = None
            team_id = None
            team_name = None
            
            # Try to find player by jersey number - search in BOTH teams
            if ev['player_number']:
                cursor.execute("""
                    SELECT player_id, team_id FROM players WHERE team_id = ? AND jersey_number = ?
                """, (home_team_id, int(ev['player_number'])))
                home_row = cursor.fetchone()
                
                cursor.execute("""
                    SELECT player_id, team_id FROM players WHERE team_id = ? AND jersey_number = ?
                """, (away_team_id, int(ev['player_number'])))
                away_row = cursor.fetchone()
                
                if home_row and not away_row:
                    player_id = home_row['player_id']
                    team_id = home_team_id
                    team_name = match_info['home_team']
                elif away_row and not home_row:
                    player_id = away_row['player_id']
                    team_id = away_team_id
                    team_name = match_info['away_team']
                elif home_row and away_row:
                    # Both teams have this number - try to match by name
                    player_name_norm = normalize_name(remove_polish_chars(ev['player_full_name'])) if ev['player_full_name'] else ""
                    
                    # Check home team player name
                    cursor.execute("SELECT name FROM players WHERE player_id = ?", (home_row['player_id'],))
                    home_name = normalize_name(remove_polish_chars(cursor.fetchone()['name']))
                    
                    # Check away team player name
                    cursor.execute("SELECT name FROM players WHERE player_id = ?", (away_row['player_id'],))
                    away_name = normalize_name(remove_polish_chars(cursor.fetchone()['name']))
                    
                    # Smart name matching - extract first letter and last name
                    def extract_name_parts(name):
                        """Extract first letter and last word (surname) from name"""
                        parts = name.split()
                        if not parts:
                            return "", ""
                        first_letter = parts[0][0] if parts[0] else ""
                        surname = parts[-1] if parts else ""
                        return first_letter.lower(), surname.lower()
                    
                    widget_first, widget_surname = extract_name_parts(player_name_norm)
                    home_first, home_surname = extract_name_parts(home_name)
                    away_first, away_surname = extract_name_parts(away_name)
                    
                    # Match by first letter + surname (handles middle names like "T. Christian Brand" matching "T. Brand")
                    home_match = (widget_first == home_first and widget_surname == home_surname)
                    away_match = (widget_first == away_first and widget_surname == away_surname)
                    
                    # Also try substring matching as fallback
                    if not home_match:
                        home_match = player_name_norm in home_name or home_name in player_name_norm
                    if not away_match:
                        away_match = player_name_norm in away_name or away_name in player_name_norm
                    
                    if away_match and not home_match:
                        player_id = away_row['player_id']
                        team_id = away_team_id
                        team_name = match_info['away_team']
                    elif home_match and not away_match:
                        player_id = home_row['player_id']
                        team_id = home_team_id
                        team_name = match_info['home_team']
                    elif home_match and away_match:
                        # Both match - default to home
                        player_id = home_row['player_id']
                        team_id = home_team_id
                        team_name = match_info['home_team']
                    else:
                        # No match - default to home
                        player_id = home_row['player_id']
                        team_id = home_team_id
                        team_name = match_info['home_team']
            
            # If still no team, try to find by player name in both teams
            if team_id is None and ev['player_full_name']:
                player_name_norm = normalize_name(remove_polish_chars(ev['player_full_name']))
                
                for search_team_id, search_team_name in [(home_team_id, match_info['home_team']), 
                                                          (away_team_id, match_info['away_team'])]:
                    cursor.execute("SELECT player_id, name FROM players WHERE team_id = ?", (search_team_id,))
                    for row in cursor.fetchall():
                        db_name = normalize_name(remove_polish_chars(row['name']))
                        if player_name_norm in db_name or db_name in player_name_norm:
                            player_id = row['player_id']
                            team_id = search_team_id
                            team_name = search_team_name
                            break
                    if team_id:
                        break
            
            # Special handling for POINT_SCORED: use scoring_team_name to determine team
            if ev['action_type'] == 'POINT_SCORED' and ev.get('scoring_team_name'):
                scoring_name = normalize_name(remove_polish_chars(ev['scoring_team_name']))
                home_normalized = normalize_name(remove_polish_chars(match_info['home_team']))
                away_normalized = normalize_name(remove_polish_chars(match_info['away_team']))
                
                # Partial match - check if scoring_name contains key words from team names
                if scoring_name in home_normalized or home_normalized in scoring_name:
                    team_id = home_team_id
                    team_name = match_info['home_team']
                elif scoring_name in away_normalized or away_normalized in scoring_name:
                    team_id = away_team_id
                    team_name = match_info['away_team']
                else:
                    # Fallback: check if any significant word matches
                    for word in scoring_name.split():
                        if len(word) > 3:  # Skip short words
                            if word in home_normalized:
                                team_id = home_team_id
                                team_name = match_info['home_team']
                                break
                            elif word in away_normalized:
                                team_id = away_team_id
                                team_name = match_info['away_team']
                                break
            
            if ev['action_type'] in ['SUBSTITUTION', 'LIBERO_REPLACEMENT']:
                player_in_id = player_id
                
                # If no player_in_id found by jersey number, try by name in BOTH teams
                if player_in_id is None and ev['player_full_name']:
                    in_name = normalize_name(remove_polish_chars(ev['player_full_name']))
                    
                    # Search in both teams
                    for search_team_id, search_team_name in [(home_team_id, match_info['home_team']), 
                                                              (away_team_id, match_info['away_team'])]:
                        cursor.execute("""
                            SELECT player_id, name FROM players WHERE team_id = ?
                        """, (search_team_id,))
                        for row in cursor.fetchall():
                            player_db_name = normalize_name(remove_polish_chars(row['name']))
                            if in_name in player_db_name or player_db_name in in_name:
                                player_in_id = row['player_id']
                                team_id = search_team_id  # Correct team based on player found!
                                team_name = search_team_name
                                break
                        if player_in_id:
                            break
            
            # Find player_out_id - also search in both teams if needed
            if ev['player_out_full_name']:
                if ev['player_out_number'] and team_id:
                    cursor.execute("""
                        SELECT player_id FROM players WHERE team_id = ? AND jersey_number = ?
                    """, (team_id, int(ev['player_out_number'])))
                    out_row = cursor.fetchone()
                    player_out_id = out_row['player_id'] if out_row else None
                else:
                    # Try by name in both teams
                    out_name = normalize_name(remove_polish_chars(ev['player_out_full_name']))
                    for search_team_id, search_team_name in [(home_team_id, match_info['home_team']), 
                                                              (away_team_id, match_info['away_team'])]:
                        cursor.execute("""
                            SELECT player_id, name FROM players WHERE team_id = ?
                        """, (search_team_id,))
                        for row in cursor.fetchall():
                            player_db_name = normalize_name(remove_polish_chars(row['name']))
                            if out_name in player_db_name or player_db_name in out_name:
                                player_out_id = row['player_id']
                                team_id = search_team_id  # Correct team based on player found!
                                team_name = search_team_name
                                break
                        if player_out_id:
                            break

            # Translate descriptions
            description = ev['action_description']
            if ev['action_type'] == 'LIBERO_REPLACEMENT':
                description = "Zmiana Libero"
            elif ev['action_type'] == 'SUBSTITUTION':
                description = "Zmiana"
            
            cursor.execute("""
                INSERT INTO events (
                    match_id, match_external_id, set_number, 
                    rally_number, event_number_in_rally, event_number_in_set,
                    player_id, player_name, 
                    player_in_id, player_in_name,
                    player_out_id, player_out_name,
                    team_id, team_name,
                    action_type, result, score_home_at_time, score_away_at_time, description,
                    season, court_side
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                match_id,
                match_external_id,
                ev['set_number'],
                ev['rally_number'],
                ev['event_number_in_rally'],
                ev['event_number_in_set'],
                player_id,
                ev['player_full_name'],
                player_in_id,
                ev['player_full_name'] if ev['action_type'] in ['SUBSTITUTION', 'LIBERO_REPLACEMENT'] else None,
                player_out_id,
                ev['player_out_full_name'],
                team_id,
                team_name,
                ev['action_type'],
                ev['result'],
                ev['set_score_home'],
                ev['set_score_away'],
                description,
                match_season,
                ev['court_side']  # Raw court side (left/right)
            ))

        conn.commit()
        print(f"Zapisano {len(events)} zdarzen do bazy danych.")
        
        # Recalculate rally_number based on SERVE boundaries
        if match_id:
            print("Przeliczanie rally_number...")
            recalculate_rally_numbers_for_match(conn, match_id)

    except Exception as e:
        conn.rollback()
        print(f"Blad bazy danych: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

def recalculate_rally_numbers_for_match(conn, match_id):
    """
    Recalculate rally_number for all events in a match.
    
    Rally definition:
    - Starts with SERVE action (any result)
    - Ends with POINT_SCORED action with result='POINT' (inclusive)
    - Events before first SERVE = rally 0
    """
    cursor = conn.cursor()
    
    # Get all unique set_numbers for this match
    cursor.execute("SELECT DISTINCT set_number FROM events WHERE match_id = ? ORDER BY set_number", (match_id,))
    set_numbers = [row['set_number'] for row in cursor.fetchall()]
    
    for set_number in set_numbers:
        # Get all events for this set, sorted by event_number_in_set
        cursor.execute("""
            SELECT event_id, event_number_in_set, action_type, result
            FROM events
            WHERE match_id = ? AND set_number = ?
            ORDER BY event_number_in_set
        """, (match_id, set_number))
        
        events = cursor.fetchall()
        if not events:
            continue
        
        # Assign rally numbers based on SERVE->POINT_SCORED boundaries
        updates = []
        current_rally = 0
        
        for event in events:
            action_type = event['action_type']
            result = event['result']
            
            # SERVE always starts a new rally (any result)
            if action_type == 'SERVE':
                current_rally += 1
            
            # Assign current rally number to this event
            updates.append((current_rally, event['event_id']))
            
            # POINT_SCORED with result='POINT' ends the rally
            # (event stays in same rally number, but next non-SERVE event would be rally 0)
        
        # Execute updates
        cursor.executemany("UPDATE events SET rally_number = ? WHERE event_id = ?", updates)
    
    conn.commit()

def parse_json_dump(json_path):
    if not os.path.exists(json_path):
        return None, None
        
    with open(json_path, 'r', encoding='utf-8', errors='replace') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            return None, None
            
    if not data:
        return None, None
        
    all_events = []
    final_match_info = None
    
    print(f"Parsowanie zrzutu JSON: {len(data)} setow.")
    
    for set_data in data:
        html_content = set_data.get('html')
        set_idx = set_data.get('set_index')
        label = set_data.get('label')
        
        if not html_content: continue
        
        print(f"Parsowanie {label} (Index {set_idx})...")
        soup = bs4.BeautifulSoup(html_content, 'html.parser')
        
        info, events = parse_soup(soup, set_number=set_idx)
        
        if info:
            final_match_info = info
            
        all_events.extend(events)
        
    return final_match_info, all_events

def main():
    print("Rozpoczynam parsowanie...")
    
    json_dump_path = 'match_data_dump.json'
    match_info = None
    events = []
    
    if os.path.exists(json_dump_path) and os.path.getsize(json_dump_path) > 5:
        print(f"Znaleziono zrzut JSON: {json_dump_path}")
        match_info, events = parse_json_dump(json_dump_path)
    
    if not match_info:
        print(f"Brak poprawnego zrzutu JSON, uzywam pliku HTML: {HTML_FILE}")
        match_info, events = parse_html(HTML_FILE)
    
    if match_info:
        print(f"Mecz: {match_info['home_team']} vs {match_info['away_team']} (Set {match_info['current_set']})")
        
        subs = [e for e in events if e['action_type'] == 'SUBSTITUTION']
        liberos = [e for e in events if e['action_type'] == 'LIBERO_REPLACEMENT']
        
        print(f"\n--- Znaleziono {len(subs)} zmian ---")
        print(f"--- Znaleziono {len(liberos)} zmian Libero ---")
        
        if liberos:
            print("\nPrzykladowe zmiany Libero:")
            for i, lib in enumerate(liberos[:5]):
                print(f"{i+1}. {lib['club']} | {lib['player_out_full_name']} <-> {lib['player_full_name']}")

        save_to_db(match_info, events)
    else:
        print("Nie udalo sie pobrac informacji o meczu.")

if __name__ == "__main__":
    main()
