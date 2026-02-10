"""
Scraper składów startowych z widgetów meczowych PlusLiga.

Ten skrypt:
1. Pobiera mecze które mają widget_url ale nie mają jeszcze składów
2. Otwiera widget w przeglądarce Selenium
3. Dla każdego seta wyodrębnia 6 zawodników na pozycjach P1-P6
4. Zapisuje do tabeli `set_lineups`

Użycie:
    python lineup_scraper.py              # Wszystkie mecze bez składów
    python lineup_scraper.py 123          # Konkretny mecz (ID)

Wymagania:
    - Chrome/Chromium zainstalowany
    - ChromeDriver w PATH
    - Zawodnicy muszą być wcześniej w tabeli `players`

Struktura HTML widgetu:
    vsw-court-new-play-by-play           # Kontener boiska
        .court-team-players               # Strona boiska (lewa/prawa)
            .zone-1 ... .zone-6           # Pozycje P1-P6
                .shirt-number             # Numer koszulki
"""
import sys
import os
import sqlite3
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Dodajemy katalog nadrzędny do ścieżki Python
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Ścieżka do bazy danych (względem lokalizacji tego pliku)
DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
    'data', 'volley_fanatics.db'
)


def get_db_connection():
    """Zwraca połączenie z bazą danych z Row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_matches_to_scrape(conn):
    """
    Pobiera mecze do scrapowania składów.
    
    Kryteria:
    - Ma widget_url (widget jest dostępny)
    - Nie ma jeszcze wpisów w set_lineups
    
    Zwraca:
        Lista wierszy z tabeli matches
    """
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM matches 
        WHERE widget_url IS NOT NULL 
          AND widget_url != ''
          AND id NOT IN (SELECT DISTINCT match_id FROM set_lineups)
    """)
    return cursor.fetchall()


def get_player_id(conn, team_id, jersey_number):
    """
    Znajduje ID zawodnika po numerze koszulki i drużynie.
    
    Argumenty:
        conn: Połączenie z bazą danych
        team_id: ID drużyny
        jersey_number: Numer koszulki
        
    Zwraca:
        ID zawodnika lub None jeśli nie znaleziono
    """
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM players WHERE team_id = ? AND jersey_number = ?", (team_id, jersey_number))
    row = cursor.fetchone()
    if row:
        return row['id']
    return None

def scrape_lineups():
    """
    Główna funkcja scrapująca składy startowe.
    
    ALGORYTM:
    1. Pobiera listę meczów bez składów
    2. Dla każdego meczu otwiera widget Selenium
    3. Dla każdego seta:
       a. Klika na zakładkę seta
       b. Szuka kontenera boiska
       c. Wyodrębnia numery koszulek z pozycji zone-1 do zone-6
       d. Identyfikuje która strona to gospodarze/goście
       e. Zapisuje do bazy danych
    
    Identyfikacja drużyny:
        Widget nie mówi wprost która strona to która drużyna.
        Skrypt porównuje znalezione numery koszulek z roster'em obu drużyn
        i przypisuje stronę do drużyny z większą liczbą dopasowań.
    """
    conn = get_db_connection()
    
    # Opcjonalny argument - ID konkretnego meczu do debugowania
    target_match_id = None
    if len(sys.argv) > 1:
        try:
            target_match_id = int(sys.argv[1])
            print(f"Debugowanie meczu ID: {target_match_id}")
        except ValueError:
            pass

    matches = get_matches_to_scrape(conn)
    if target_match_id:
        matches = [m for m in matches if m['id'] == target_match_id]
        
    print(f"Znaleziono {len(matches)} meczów do scrapowania.")
    
    if not matches:
        conn.close()
        return

    # Konfiguracja przeglądarki Chrome
    options = webdriver.ChromeOptions()
    options.add_argument('--no-sandbox')           # Wymagane na niektórych systemach
    options.add_argument('--disable-dev-shm-usage') # Zapobiega crashom
    # options.add_argument('--headless')           # Odkomentuj dla trybu bez okna
    
    driver = webdriver.Chrome(options=options)
    
    try:
        for match in matches:
            match_id = match['id']
            widget_url = match['widget_url']
            print(f"Scraping match {match_id}: {widget_url}")
            
            driver.get(widget_url)
            
            # Wait for widget load
            try:
                WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-tabs-new-play-by-play")))
            except Exception as e:
                print(f"Timeout loading widget: {e}")
                continue

            # Find set tabs
            try:
                tabs = driver.find_elements(By.CSS_SELECTOR, "vsw-tabs-new-play-by-play div.switch-item")
            except Exception:
                print("Could not find set tabs.")
                continue

            for i, tab in enumerate(tabs):
                set_number = i + 1
                print(f"  Processing Set {set_number}...")
                
                try:
                    # 1. Wait for overlay to disappear
                    WebDriverWait(driver, 5).until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".loading-overlay")))
                    
                    # 2. Click tab
                    driver.execute_script("arguments[0].click();", tab)
                    
                    # 3. Wait for overlay again
                    WebDriverWait(driver, 5).until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".loading-overlay")))
                    
                    # 4. Wait for numbers
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, ".court-team-players .shirt-number, .court-team-players .badge-number"))
                    )
                    
                except Exception as e:
                    print(f"  Warning: Navigation hiccup for set {set_number} (trying to continue): {e}")

                # Get court container
                try:
                    court_containers = driver.find_elements(By.CSS_SELECTOR, "vsw-court-new-play-by-play")
                    
                    valid_court_teams = []
                    
                    for container in court_containers:
                        teams = container.find_elements(By.CSS_SELECTOR, ".court-team-players")
                        current_valid_teams = []
                        for t in teams:
                            if t.find_elements(By.CSS_SELECTOR, ".player") or t.find_elements(By.CSS_SELECTOR, ".shirt-number"):
                                current_valid_teams.append(t)
                        
                        if len(current_valid_teams) >= 2:
                            valid_court_teams = current_valid_teams
                            print(f"  Found valid court container with {len(valid_court_teams)} teams.")
                            break
                    
                    if len(valid_court_teams) < 2:
                        print(f"  Warning: Could not find any court container with 2 valid teams. Found {len(valid_court_teams)}.")
                        continue
                    
                    court_teams = valid_court_teams

                    def get_team_roster_numbers(conn, team_id):
                        cursor = conn.cursor()
                        cursor.execute("SELECT jersey_number FROM players WHERE team_id = ?", (team_id,))
                        return {row[0] for row in cursor.fetchall()}

                    home_roster = get_team_roster_numbers(conn, match['home_team_id'])
                    away_roster = get_team_roster_numbers(conn, match['away_team_id'])

                    def extract_numbers_from_side(side_element):
                        numbers = []
                        for pos in range(1, 7):
                            try:
                                zone_selector = f".zone-{pos}"
                                zone_el = side_element.find_element(By.CSS_SELECTOR, zone_selector)
                                number_el = None
                                try:
                                    number_el = zone_el.find_element(By.CSS_SELECTOR, ".shirt-number")
                                except:
                                    try:
                                        number_el = zone_el.find_element(By.CSS_SELECTOR, ".badge-number")
                                    except:
                                        pass
                                if number_el:
                                    txt = number_el.text.strip()
                                    if txt.isdigit():
                                        numbers.append(int(txt))
                            except:
                                pass
                        return numbers

                    max_retries = 3
                    for attempt in range(max_retries):
                        numbers_0 = extract_numbers_from_side(court_teams[0])
                        numbers_1 = extract_numbers_from_side(court_teams[1])
                        
                        matches_0_home = len(set(numbers_0) & home_roster)
                        matches_1_home = len(set(numbers_1) & home_roster)
                        matches_0_away = len(set(numbers_0) & away_roster)
                        matches_1_away = len(set(numbers_1) & away_roster)
                        
                        print(f"    Side 0 matches: Home={matches_0_home}, Away={matches_0_away}. Numbers: {numbers_0}")
                        print(f"    Side 1 matches: Home={matches_1_home}, Away={matches_1_away}. Numbers: {numbers_1}")
                        
                        side_0_team_id = None
                        side_1_team_id = None
                        
                        if matches_0_home > matches_0_away: side_0_team_id = match['home_team_id']
                        elif matches_0_away > matches_0_home: side_0_team_id = match['away_team_id']
                            
                        if matches_1_home > matches_1_away: side_1_team_id = match['home_team_id']
                        elif matches_1_away > matches_1_home: side_1_team_id = match['away_team_id']
                            
                        if side_0_team_id and not side_1_team_id:
                            side_1_team_id = match['away_team_id'] if side_0_team_id == match['home_team_id'] else match['home_team_id']
                        elif side_1_team_id and not side_0_team_id:
                            side_0_team_id = match['away_team_id'] if side_1_team_id == match['home_team_id'] else match['home_team_id']
                        
                        if side_0_team_id and side_1_team_id and side_0_team_id != side_1_team_id:
                            def process_and_save(side_element, team_id):
                                found_count = 0
                                for pos in range(1, 7):
                                    try:
                                        zone_selector = f".zone-{pos}"
                                        zone_el = side_element.find_element(By.CSS_SELECTOR, zone_selector)
                                        number_el = None
                                        try:
                                            number_el = zone_el.find_element(By.CSS_SELECTOR, ".shirt-number")
                                        except:
                                            try:
                                                number_el = zone_el.find_element(By.CSS_SELECTOR, ".badge-number")
                                            except:
                                                pass
                                        
                                        if number_el:
                                            txt = number_el.text.strip()
                                            if txt.isdigit():
                                                jersey_number = int(txt)
                                                found_count += 1
                                                player_id = get_player_id(conn, team_id, jersey_number)
                                                if player_id:
                                                    cursor = conn.cursor()
                                                    cursor.execute("SELECT 1 FROM set_lineups WHERE match_id=? AND set_number=? AND team_id=? AND position=?", 
                                                                   (match_id, set_number, team_id, pos))
                                                    if not cursor.fetchone():
                                                        cursor.execute("""
                                                            INSERT INTO set_lineups (match_id, match_external_id, set_number, team_id, player_id, position, season)
                                                            VALUES (?, ?, ?, ?, ?, ?, ?)
                                                        """, (match_id, match['external_id'], set_number, team_id, player_id, pos, match['season']))
                                                        conn.commit()
                                                        print(f"      Saved T{team_id} P{pos}: #{jersey_number}")
                                                else:
                                                    print(f"      Player #{jersey_number} (Team {team_id}) not found in DB")
                                    except:
                                        pass
                                return found_count

                            print(f"    Identified: Side 0 = Team {side_0_team_id}, Side 1 = Team {side_1_team_id}")
                            c0 = process_and_save(court_teams[0], side_0_team_id)
                            c1 = process_and_save(court_teams[1], side_1_team_id)
                            
                            if c0 >= 6 and c1 >= 6:
                                break
                            else:
                                print(f"    Found {c0} and {c1} players. Retrying...")
                        
                        else:
                            print(f"    Could not identify sides (S0:{side_0_team_id}, S1:{side_1_team_id}). Retrying...")

                        if attempt < max_retries - 1:
                            time.sleep(2)
                        else:
                            print("    Max retries reached. Saving whatever was possible or skipping.")

                except Exception as e:
                    print(f"  Error extracting lineup for set {set_number}: {e}")

    finally:
        driver.quit()
        conn.close()

if __name__ == "__main__":
    scrape_lineups()