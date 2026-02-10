import requests
from bs4 import BeautifulSoup
import sqlite3
import time
import os
import sys
import io

# Force UTF-8 encoding for stdout and stderr to prevent agent crashes
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
# Add parent directory (scripts/) to path to find player_utils
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from player_utils import find_player_id

# Add parent directory to path to allow importing if needed, though we run as script
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def remove_polish_chars(text):
    """Replaces Polish characters with their ASCII equivalents."""
    if not text:
        return text
    
    replacements = {
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
        'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N', 'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z'
    }
    
    for pl, ascii_rep in replacements.items():
        text = text.replace(pl, ascii_rep)
    return text

def scrape_team_players(team_id, external_id, tour_id):
    # Use tour_id in URL for specific season
    url = f"https://www.plusliga.pl/teams/tour/{tour_id}/id/{external_id}.html"
    print(f"Fetching {url}...")
    
    try:
        response = requests.get(url)
        response.raise_for_status()
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return []

    soup = BeautifulSoup(response.text, 'html.parser')
    players = []
    
    boxes = soup.find_all('div', class_='sorting-team-box')
    print(f"Found {len(boxes)} player boxes.")
    
    for box in boxes:
        try:
            # Name
            name_elem = box.find('h3')
            if not name_elem: continue
            name = remove_polish_chars(name_elem.get_text(strip=True))
            
            # Number
            # Found in <h2> tag
            number = None
            number_elem = box.find('h2')
            if number_elem:
                number = number_elem.get_text(strip=True)
            
            # Position
            # Found in <h4> tag
            position = None
            position_elem = box.find('h4')
            if position_elem:
                position = remove_polish_chars(position_elem.get_text(strip=True))
            
            # Fallback to text content search if h4 not found
            if not position:
                text_content = remove_polish_chars(box.get_text(" ", strip=True))
                known_positions = [
                    "Przyjmujacy", "Atakujacy", "Srodkowy", "Rozgrywajacy", "Libero"
                ]
                for pos in known_positions:
                    if pos in text_content:
                        position = pos
                        break
            
            if name and position:
                # Format name to F. Lastname
                # Example: "Lukasz Kaczmarek" -> "L. Kaczmarek"
                parts = name.split()
                if len(parts) >= 2:
                    formatted_name = f"{parts[0][0]}. {' '.join(parts[1:])}"
                    
                    players.append({
                        'name': formatted_name,
                        'number': number,
                        'position': position
                    })
                else:
                    # Single name? Keep as is or skip?
                    # Keep as is if position exists.
                    players.append({
                        'name': name,
                        'number': number,
                        'position': position
                    })
        except Exception as e:
            print(f"Error parsing box: {e}")
            
    return players

def update_players(team_id, players, season):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    updated_count = 0
    
    for p in players:
        # Check if player exists for this team AND season
        cursor.execute("SELECT id FROM players WHERE team_id = ? AND name = ? AND season = ?", 
                       (team_id, p['name'], season))
        row = cursor.fetchone()
        
        if row:
            player_id = row['id']
            # Update position and number
            updates = []
            params = []
            
            if p['position']:
                updates.append("position = ?")
                params.append(p['position'])
                
            if p['number']:
                updates.append("jersey_number = ?")
                params.append(p['number'])
            
            if updates:
                sql = f"UPDATE players SET {', '.join(updates)} WHERE id = ?"
                params.append(player_id)
                cursor.execute(sql, params)
                updated_count += 1
        else:
            # Player not in DB for this season? Insert them.
            print(f"New player found for {season}: {p['name']} ({p['position']})")
            cursor.execute("INSERT INTO players (team_id, name, jersey_number, position, season) VALUES (?, ?, ?, ?, ?)",
                           (team_id, p['name'], p['number'], p['position'], season))
            updated_count += 1
            
    conn.commit()
    conn.close()
    print(f"Updated/Inserted {updated_count} players for team {team_id} in season {season}.")

def main():
    import argparse
    
    # Season tour IDs (same as season_scraper.py)
    SEASONS = {
        "2025/2026": 52,
        "2024/2025": 47,
        "2023/2024": 44,
        "2022/2023": 41,
        "2021/2022": 38,
        "2020/2021": 35,
        "2019/2020": 32,
        "2018/2019": 29,
        "2017/2018": 27,
    }
    
    parser = argparse.ArgumentParser(description='Scrape team players from PlusLiga')
    parser.add_argument('--season', type=str, default='2025/2026',
                        choices=list(SEASONS.keys()),
                        help='Season to scrape (default: 2025/2026)')
    parser.add_argument('--team-id', type=int, default=None,
                        help='Specific team ID to scrape (optional)')
    args = parser.parse_args()
    
    season = args.season
    tour_id = SEASONS[season]
    target_team_id = args.team_id
    
    print(f"Scraping players for season: {season} (tour_id: {tour_id})")
    if target_team_id:
        print(f"Targeting Team ID: {target_team_id}")

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # We need to handle teams for the specific season.
    # Since we just migrated, teams have '2025/2026'.
    # If we run for a new season, we might need to insert the team first if it doesn't exist for that season?
    # Or we assume teams exist?
    # The scraper logic iterates over teams in DB.
    # If we are scraping a PAST season, the team might exist in DB under '2025/2026' but not '2024/2025'.
    # We should probably fetch ALL unique external_ids from teams (ignoring season) to know which teams to scrape,
    # and then insert/update the team entry for the target season.
    
    cursor.execute("SELECT DISTINCT external_id, name FROM teams WHERE external_id IS NOT NULL")
    unique_teams = cursor.fetchall()
    conn.close()
    
    print(f"Found {len(unique_teams)} unique teams to process.")
    
    for team_info in unique_teams:
        external_id = team_info['external_id']
        name = remove_polish_chars(team_info['name'])
        
        # Ensure team exists for this season
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if team exists by (external_id, season) pair
        cursor.execute("SELECT id FROM teams WHERE external_id = ? AND season = ?", (external_id, season))
        team_row = cursor.fetchone()
        
        team_id = None
        if team_row:
            team_id = team_row['id']
        else:
            # Insert team for this season
            print(f"Creating team entry for {name} in season {season}...")
            cursor.execute("INSERT INTO teams (name, external_id, season) VALUES (?, ?, ?)", (name, external_id, season))
            team_id = cursor.lastrowid
            conn.commit()
        conn.close()
        
        if target_team_id and team_id != target_team_id:
            continue
            
        print(f"\nProcessing {name} (ID: {external_id})...")
        
        players = scrape_team_players(team_id, external_id, tour_id)
        if players:
            update_players(team_id, players, season)
        time.sleep(1) # Be nice

if __name__ == "__main__":
    main()
