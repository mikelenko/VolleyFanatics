"""
Scraper sezonu PlusLiga - pobiera listę meczów z plusliga.pl.

Ten skrypt:
1. Pobiera stronę HTML sezonu z plusliga.pl
2. Parsuje informacje o meczach (drużyny, wyniki, daty, fazy)
3. Zapisuje mecze do tabeli `matches`

Użycie:
    python season_scraper.py --season "2025/2026"
    
Ważne:
    - Drużyny muszą być wcześniej załadowane przez teams_scraper.py
    - Skrypt używa match_url_id jako unikalnego identyfikatora meczu
    - Obsługuje różne formaty HTML (gamesbox, game-box)
"""
import requests
from bs4 import BeautifulSoup
import sqlite3
import re
import argparse
from datetime import datetime

# Ścieżka do bazy danych
DB_NAME = "data/volley_fanatics.db"

# =============================================================================
# KONFIGURACJA SEZONÓW
# =============================================================================
# ID sezonów z plusliga.pl (z dropdown na stronie)
# Kolejność: nazwa sezonu -> ID w URL
SEASONS = {
    "2025/2026": "52",
    "2024/2025": "47",
    "2023/2024": "44",
    "2022/2023": "41",
    "2021/2022": "38",
    "2020/2021": "35",
    "2019/2020": "32",
    "2018/2019": "29",
    "2017/2018": "27",
}

# Domyślny sezon (najnowszy)
DEFAULT_SEASON_ID = "52" 
DEFAULT_SEASON_NAME = "2025/2026"


def get_db_connection():
    """Zwraca połączenie z bazą danych z Row factory."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # Dostęp do kolumn po nazwie
    return conn

def remove_polish_chars(text):
    """
    Zamienia polskie znaki diakrytyczne na ich ASCII odpowiedniki.
    
    Potrzebne do porównywania nazw drużyn z różnych źródeł.
    
    Przykład:
        >>> remove_polish_chars("ZAKSA Kędzierzyn-Koźle")
        'ZAKSA Kedzierzyn-Kozle'
    """
    if not text:
        return text
    
    # Mapowanie znak polski -> odpowiednik ASCII
    replacements = {
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
        'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N', 'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z'
    }
    
    for pl, ascii_rep in replacements.items():
        text = text.replace(pl, ascii_rep)
    return text


def normalize_name(name):
    """
    Normalizuje nazwę drużyny do porównywania.
    
    Małe litery, bez spacji, bez znaków specjalnych.
    Używane do dopasowywania drużyn gdy nazwy się różnią.
    
    Przykład:
        >>> normalize_name("ZAKSA Kędzierzyn-Koźle")
        'zasakedzierzynkozle'
    """
    if not name:
        return ""
    name = remove_polish_chars(name).lower()
    return re.sub(r'[^a-z0-9]', '', name)

# =============================================================================
# SŁOWA KLUCZOWE DO DOPASOWYWANIA DRUŻYN
# =============================================================================
# Używane gdy nazwa drużyny na stronie różni się od nazwy w bazie.
# Format: klucz_drużyny -> lista słów kluczowych do dopasowania
#
# Przykład: "Aluron CMC Warta Zawiercie" pasuje do ['warta', 'zawiercie', 'aluron']
TEAM_KEYWORDS = {
    'zawiercie': ['warta', 'zawiercie', 'aluron'],
    'resovia': ['resovia', 'rzeszow'],
    'barkom': ['barkom', 'lwow', 'kazany'],
    'lublin': ['lublin', 'luk', 'bogdanka'],
    'gorzow': ['gorzow', 'cuprum', 'stilon'],
    'gdansk': ['gdansk', 'trefl'],
    'olsztyn': ['olsztyn', 'azs', 'indykpol'],
    'chelm': ['chelm', 'chks', 'inpost'],
    'jastrzebie': ['jastrzebski', 'jastrzebie', 'wegiel', 'jsw'],
    'belchatow': ['belchatow', 'skra'],
    'warszawa': ['warszawa', 'projekt', 'verva', 'onico'],
    'czestochowa': ['czestochowa', 'norwid', 'politechnika', 'steam'],
    'suwalki': ['suwalki', 'slepsk', 'malow'],
    'kedzierzyn': ['kedzierzyn', 'kozle', 'zaksa'],
    'katowice': ['katowice', 'gks'],
    'bedzin': ['bedzin', 'mks'],
    'nysa': ['nysa', 'stal', 'psg'],
    'radom': ['radom', 'czarni', 'cerrad'],
    'bielsko': ['bielsko', 'biala', 'bbts'],
    'bydgoszcz': ['bydgoszcz', 'visla', 'luczniczka', 'chemik'],
    'szczecin': ['szczecin', 'stocznia'],
    'kielce': ['kielce', 'dafi', 'spolem'],
}

def fetch_season_page(season_id):
    """
    Pobiera stronę HTML sezonu z plusliga.pl.
    
    Argumenty:
        season_id: ID sezonu z SEASONS dict (np. "52" dla 2025/2026)
        
    Zwraca:
        str: HTML strony sezonu
        
    Efekt uboczny:
        Zapisuje HTML do pliku latest_season.html (do debugowania)
    """
    url = f"https://www.plusliga.pl/games/tour/{season_id}/nocookies/1.html"
    print(f"Pobieranie strony sezonu: {url}")
    response = requests.get(url)
    response.raise_for_status()
    
    # Zapisujemy HTML do pliku (do debugowania)
    with open("latest_season.html", "w", encoding="utf-8") as f:
        f.write(response.text)
    return response.text

def parse_date(date_str, season_name=None):
    """
    Parsuje string daty z PlusLiga. Obsługuje wiele formatów.
    
    Plusliga używa różnych formatów dat:
    - Polski: "niedziela, 30 lis, 20:00"
    - Standardowy: "04.05.2019, 20:30"
    - ISO: "2019-05-04 20:30:00"
    
    Argumenty:
        date_str: String z datą do sparsowania
        season_name: Opcjonalny sezon (np. '2018/2019') do określenia roku
        
    Zwraca:
        datetime lub None jeśli nie udało się sparsować
    """
    if not date_str:
        return None
    
    date_str = date_str.strip()
    
    # Polish month abbreviations mapping
    polish_months = {
        'sty': 1, 'styczeń': 1, 'stycznia': 1,
        'lut': 2, 'luty': 2, 'lutego': 2,
        'mar': 3, 'marzec': 3, 'marca': 3,
        'kwi': 4, 'kwiecień': 4, 'kwietnia': 4,
        'maj': 5, 'maja': 5,
        'cze': 6, 'czerwiec': 6, 'czerwca': 6,
        'lip': 7, 'lipiec': 7, 'lipca': 7,
        'sie': 8, 'sierpień': 8, 'sierpnia': 8,
        'wrz': 9, 'wrzesień': 9, 'września': 9,
        'paź': 10, 'październik': 10, 'października': 10,
        'paz': 10,  # without special char
        'lis': 11, 'listopad': 11, 'listopada': 11,
        'gru': 12, 'grudzień': 12, 'grudnia': 12
    }
    
    # Try Polish format first: "niedziela, 30 lis, 20:00"
    # Format: <day_name>, <day> <month_abbr>, <time>
    import re
    polish_pattern = r'[a-zęółćńśźżą]+,?\s+(\d{1,2})\s+([a-zęółćńśźżą]+),?\s+(\d{1,2}):(\d{2})'
    match = re.search(polish_pattern, date_str.lower())
    if match:
        day = int(match.group(1))
        month_name = match.group(2)
        hour = int(match.group(3))
        minute = int(match.group(4))
        
        month = polish_months.get(month_name)
        if month:
            # Determine year from season
            year = datetime.now().year
            if season_name:
                try:
                    # For season "2018/2019", use second year (2019) as matches span both years
                    year = int(season_name.split('/')[1])
                except:
                    pass
            
            try:
                return datetime(year, month, day, hour, minute)
            except ValueError:
                pass
    
    # Standard formats
    formats = [
        "%d.%m.%Y, %H:%M",     # Full format: 04.05.2019, 20:30
        "%d.%m.%Y %H:%M",      # Without comma: 04.05.2019 20:30
        "%d.%m.%Y",            # Date only: 04.05.2019
        "%Y-%m-%d %H:%M:%S",   # ISO format
        "%Y-%m-%d",            # ISO date only
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    # If all formats failed, log and return None
    print(f"[WARNING] Could not parse date: '{date_str}'")
    return None

def parse_season_page(html):
    soup = BeautifulSoup(html, 'html.parser')
    
    matches = []
    teams = {} # team_url_id -> name
    name_to_id = {} # name -> team_url_id (for fallback)
    normalized_to_id = {} # normalized name -> team_url_id (for better matching)
    
    # Direct search for all match elements
    # "gamesbox" are usually in the slider/top
    # "game-box" are in the list below
    gamesboxes = soup.find_all('div', class_='gamesbox')
    game_boxes = soup.find_all('div', class_='game-box')
    
    all_elements = gamesboxes + game_boxes
    print(f"Found {len(gamesboxes)} gamesbox and {len(game_boxes)} game-box elements. Total: {len(all_elements)}")
    
    # First Pass: Scan ENTIRE collection for any team links to build map
    for element in all_elements:
        # Find all team links in this box (including panels, history, etc.)
        links = element.find_all('a', href=re.compile(r'/teams/id/\d+'))
        for link in links:
            href = link['href']
            id_match = re.search(r'/teams/id/(\d+)', href)
            if id_match:
                ext_id = id_match.group(1)
                name = remove_polish_chars(link.get_text(strip=True))
                if not name:
                    parent = link.find_parent('div', class_='team') or link.find_parent('div', class_='game-team')
                    if parent:
                        name_div = parent.find('div', class_='name') or parent # sometimes parent text is name
                        if name_div:
                            name = remove_polish_chars(name_div.get_text(strip=True))
                
                if name and ext_id:
                    name_to_id[name] = ext_id
                    teams[ext_id] = name
                    normalized_to_id[normalize_name(name)] = ext_id

    print(f"Mapped {len(name_to_id)} teams.")

    # Second Pass: Parse Matches
    for element in all_elements:
        # Determine type
        is_gamesbox = 'gamesbox' in element.get('class', [])
        
        # Try to get ID from parent if not on element (for game-box, parent section has data-game-id sometimes)
        game_id = element.get('data-game-id')
        if not game_id and not is_gamesbox:
            parent_section = element.find_parent('section', class_='ajax-synced-games')
            if parent_section:
                game_id = parent_section.get('data-game-id')
        
        if not game_id:
            continue
            
        # Phase and Stage
        current_phase = "Unknown"
        current_stage = "Unknown"
        
        # Find phase/stage info by traversing up the DOM tree
        # Structure: section.filterable-content[data-phase] > header > h4 > section.ajax-synced-games > div.game-box
        # We need to find the OUTER section with data-phase (not ajax-synced-games)
        
        parent = element.parent
        for _ in range(8):  # Check up to 8 levels up (increased from 4)
            if not parent: 
                break
            if parent.name == 'section' and 'filterable-content' in parent.get('class', []):
                # Skip the ajax-synced-games section - we want the outer one with data-phase
                if 'ajax-synced-games' in parent.get('class', []):
                    parent = parent.parent
                    continue
                    
                # Extract Stage from data-phase attribute
                data_phase = parent.get('data-phase')
                if data_phase:
                    current_stage = remove_polish_chars(data_phase)
                
                # Check if this section has a header with h4
                header_node = parent.find('header', recursive=False)
                if header_node:
                    h4 = header_node.find('h4')
                    if h4:
                        current_phase = remove_polish_chars(h4.get_text(strip=True))
                        # Clean up "Kolejka: " prefix if present
                        if "Kolejka:" in current_phase:
                            current_phase = current_phase.replace("Kolejka:", "").strip()
                        break
            parent = parent.parent
            
        # Extract Match URL
        match_url = None
        more_btn = element.find('a', string=lambda t: t and 'Więcej' in t)
        if more_btn and 'href' in more_btn.attrs:
             href = more_btn['href']
             if href.startswith('http'):
                match_url = href
             else:
                match_url = f"https://www.plusliga.pl{href}"
        
        if not match_url:
            match_link = element.find('a', href=re.compile(r'/(games/action/show/id|spcup/id)/\d+'))
            if match_link:
                href = match_link['href']
                if href.startswith('http'):
                    match_url = href
                else:
                    match_url = f"https://www.plusliga.pl{href}"

        # Initialize vars
        date_str = ""
        name_a = ""
        name_b = ""
        score_home = 0
        score_away = 0
        set_scores = []

        if is_gamesbox:
            # Parse gamesbox structure
            header = element.find('div', class_='gamesbox-header')
            body = element.find('div', class_='gamesbox-body')
            if not body: continue
            
            date_div = header.find('div', class_='date')
            date_str = date_div.get_text(strip=True) if date_div else ""
            
            team_divs = body.find_all('div', class_='team')
            if len(team_divs) >= 2:
                name_a = remove_polish_chars(team_divs[0].find('div', class_='name').get_text(strip=True))
                name_b = remove_polish_chars(team_divs[1].find('div', class_='name').get_text(strip=True))
            
            score_div = body.find('div', class_='score')
            if score_div:
                spans = score_div.find_all('span', recursive=False)
                valid_spans = [s for s in spans if s.get_text(strip=True).isdigit()]
                if len(valid_spans) >= 2:
                    score_home = int(valid_spans[0].get_text(strip=True))
                    score_away = int(valid_spans[1].get_text(strip=True))
            
        else:
            # Parse game-box structure
            date_div = element.find('div', class_='game-date')
            date_str = date_div.get_text(strip=True) if date_div else ""
            
            # Teams
            # game-team left/right
            team_left = element.select_one('.game-team.left')
            team_right = element.select_one('.game-team.right')
            
            if team_left: name_a = remove_polish_chars(team_left.get_text(strip=True))
            if team_right: name_b = remove_polish_chars(team_right.get_text(strip=True))
            
            # Score
            result_box = element.find('div', class_='game-result')
            if result_box:
                spans = result_box.find_all('span', class_='game-score')
                if len(spans) >= 2:
                    # Check for '...'
                    s1 = spans[0].get_text(strip=True)
                    s2 = spans[1].get_text(strip=True)
                    if s1.isdigit(): score_home = int(s1)
                    if s2.isdigit(): score_away = int(s2)

        # Resolve IDs - try exact match first, then normalized fallback
        ext_id_a = name_to_id.get(name_a) or normalized_to_id.get(normalize_name(name_a))
        ext_id_b = name_to_id.get(name_b) or normalized_to_id.get(normalize_name(name_b))
        
        matches.append({
            'match_url_id': game_id,
            'match_url': match_url,
            'date_str': date_str,
            'team_a_ext_id': ext_id_a,
            'team_b_ext_id': ext_id_b,
            'team_a_name': name_a,  # For fallback name matching
            'team_b_name': name_b,  # For fallback name matching
            'score_home': score_home,
            'score_away': score_away,
            'phase': current_phase,
            'stage': current_stage,
            'sets': set_scores # Empty for now for game-box, can be improved later
        })
            
    return matches, teams

def save_data(matches, teams, season_name):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    print(f"Saving {len(teams)} teams and {len(matches)} matches...")
    
    # NOTE: We no longer create teams here - use teams_scraper.py instead
    # This prevents duplicate team entries with different names
    
    # Build lookup from database - now using (team_url_id, season) as key
    cursor.execute("SELECT team_id, name, team_url_id, season FROM teams WHERE season = ?", (season_name,))
    season_teams = cursor.fetchall()
    
    # Create lookup dictionaries for this season
    ext_id_to_team_id = {}  # team_url_id -> team.id (for this season)
    name_to_team_id = {}     # exact name -> team.id
    normalized_to_team_id = {}  # normalized name -> team.id
    
    for row in season_teams:
        team_id, team_name, ext_id = row['team_id'], row['name'], row['team_url_id']
        if ext_id:
            ext_id_to_team_id[ext_id] = team_id
        if team_name:
            name_to_team_id[team_name] = team_id
            normalized_to_team_id[normalize_name(team_name)] = team_id
    
    def find_team_id(ext_id, name):
        """Find team_id by team_url_id first, then by name matching."""
        # Try team_url_id first
        if ext_id and ext_id in ext_id_to_team_id:
            return ext_id_to_team_id[ext_id]
        
        # Try exact name match
        if name and name in name_to_team_id:
            return name_to_team_id[name]
        
        # Try normalized name match
        if name:
            normalized = normalize_name(name)
            if normalized in normalized_to_team_id:
                return normalized_to_team_id[normalized]
            
            # Try partial match (name contains or is contained)
            for db_normalized, team_id in normalized_to_team_id.items():
                if normalized in db_normalized or db_normalized in normalized:
                    return team_id
            
            # Try keyword-based matching
            name_lower = name.lower()
            for team_key, keywords in TEAM_KEYWORDS.items():
                # Check if any keyword appears in the search name
                if any(kw in name_lower for kw in keywords):
                    # Find team in DB that matches this key
                    for db_normalized, team_id in normalized_to_team_id.items():
                        if any(kw in db_normalized for kw in keywords):
                            return team_id
        
        return None
    
    # 2. Save Matches
    for m in matches:
        # Resolve internal team IDs using improved lookup
        team_a_id = find_team_id(m['team_a_ext_id'], m.get('team_a_name'))
        team_b_id = find_team_id(m['team_b_ext_id'], m.get('team_b_name'))
        
        # Simple date handling
        match_date = parse_date(m['date_str'], season_name)
        if not match_date:
            # Use a date from the season instead of now()
            # For season "2018/2019", use Jan 1, 2019 as fallback
            try:
                year = int(season_name.split('/')[1])
                match_date = datetime(year, 1, 1)
                print(f"[WARNING] Using fallback date {match_date} for match {m['match_url_id']}")
            except:
                match_date = datetime.now()  # Last resort
        # Determine status based on volleyball rules (Best of 5)
        if m['score_home'] == 3 or m['score_away'] == 3:
            status = 'FINISHED'
        elif m['score_home'] + m['score_away'] > 0:
            status = 'LIVE'
        else:
            status = 'SCHEDULED'
        
        # Insert/Update Match
        cursor.execute("""
            INSERT INTO matches (match_url_id, home_team_id, away_team_id, date, result_home, result_away, phase, stage, status, match_url, season)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(match_url_id) DO UPDATE SET 
                home_team_id=COALESCE(excluded.home_team_id, matches.home_team_id),
                away_team_id=COALESCE(excluded.away_team_id, matches.away_team_id),
                result_home=excluded.result_home,
                result_away=excluded.result_away,
                status=excluded.status,
                phase=excluded.phase,
                stage=excluded.stage,
                match_url=COALESCE(excluded.match_url, matches.match_url),
                season=excluded.season,
                date=excluded.date
        """, (
            m['match_url_id'], 
            team_a_id, 
            team_b_id, 
            match_date, 
            m['score_home'], 
            m['score_away'], 
            m['phase'],
            m['stage'],
            status,
            m['match_url'],
            season_name
        ))
        
        # Get match ID
        cursor.execute("SELECT match_id FROM matches WHERE match_url_id = ?", (m['match_url_id'],))
        match_id = cursor.fetchone()[0]
        
        # 3. Save Sets - REMOVED (Table deleted)
        # for s in m['sets']:
        #     cursor.execute("""
        #         INSERT INTO sets (match_id, set_number, score_home, score_away)
        #         VALUES (?, ?, ?, ?)
        #         ON CONFLICT(match_id, set_number) DO UPDATE SET
        #             score_home=excluded.score_home,
        #             score_away=excluded.score_away
        #     """, (match_id, s['set_number'], s['score_home'], s['score_away']))
        
    conn.commit()
    conn.close()
    print("Data saved successfully.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Scrape PlusLiga season data')
    parser.add_argument('--season', type=str, default=DEFAULT_SEASON_NAME, 
                        choices=list(SEASONS.keys()),
                        help=f'Season to scrape (default: {DEFAULT_SEASON_NAME})')
    args = parser.parse_args()
    
    season_name = args.season
    season_id = SEASONS.get(season_name, DEFAULT_SEASON_ID)
    
    print(f"Scraping season: {season_name} (ID: {season_id})")
    
    html = fetch_season_page(season_id)
    matches, teams = parse_season_page(html)
    print(f"Parsed {len(matches)} matches.")
    if len(matches) > 0:
        save_data(matches, teams, season_name)
