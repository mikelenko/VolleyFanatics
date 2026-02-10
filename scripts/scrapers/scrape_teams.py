"""
Unified Teams & Players Scraper for PlusLiga

Scrapes from:
- /teams/tour/{tour_id}.html - list of teams for a season
- /teams/id/{team_url_id}.html - team roster (players)

Schema:
- teams: id, name, team_url_id, season, logo_url
- players: id, name, team_id, position, jersey_number, player_url_id, season
"""
import requests
from bs4 import BeautifulSoup
import sqlite3
import re
import argparse
import os
import sys
import io
import time

# Force UTF-8 encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

# Season tour IDs from plusliga.pl
SEASONS = {
    "2025/2026": "52",
    "2024/2025": "47",
    "2023/2024": "44",
    "2022/2023": "41",
    "2021/2022": "38",
    "2020/2021": "35",
}

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def remove_polish_chars(text):
    """Replace Polish chars with ASCII."""
    if not text:
        return text
    replacements = {
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z',
        'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N', 'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z'
    }
    for pl, asc in replacements.items():
        text = text.replace(pl, asc)
    return text

def format_player_name(full_name):
    """Convert full name to 'F. Lastname' format."""
    if not full_name:
        return full_name
    parts = full_name.strip().split()
    if len(parts) >= 2:
        # First name initial + last name
        return f"{parts[0][0]}. {' '.join(parts[1:])}"
    return full_name

def scrape_teams(season_name, tour_id):
    """Scrape teams from /teams/tour/{tour_id}.html"""
    url = f"https://www.plusliga.pl/teams/tour/{tour_id}.html"
    print(f"Fetching teams: {url}")
    
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"Error: {e}")
        return []
    
    soup = BeautifulSoup(resp.text, 'html.parser')
    teams = []
    
    # Parse article.team-box elements
    for box in soup.find_all('article', class_='team-box'):
        try:
            # Get team_url_id from href="/teams/id/{id}.html"
            link = box.find('a', href=re.compile(r'/teams/id/\d+'))
            if not link:
                continue
            
            match = re.search(r'/teams/id/(\d+)', link.get('href', ''))
            if not match:
                continue
            team_url_id = match.group(1)
            
            # Get team name from h4 > a
            h4 = box.find('h4')
            name = remove_polish_chars(h4.get_text(strip=True)) if h4 else None
            if not name:
                # Fallback to img alt
                img = box.find('img')
                if img:
                    name = remove_polish_chars(img.get('alt', ''))
            
            if not name:
                continue
            
            # Get logo URL
            logo_url = None
            logo_div = box.find('div', class_='logo')
            if logo_div:
                img = logo_div.find('img')
                if img and img.get('src'):
                    src = img['src']
                    logo_url = src if src.startswith('http') else f"https://www.plusliga.pl{src}"
            
            teams.append({
                'team_url_id': team_url_id,
                'name': name,
                'logo_url': logo_url,
                'season': season_name
            })
            print(f"  Found: {name} (ID: {team_url_id})")
            
        except Exception as e:
            print(f"  Error parsing team: {e}")
    
    return teams

def scrape_players(team_url_id, tour_id, season_name):
    """Scrape players from team page /teams/id/{id}/tour/{tour_id}.html"""
    url = f"https://www.plusliga.pl/teams/id/{team_url_id}/tour/{tour_id}.html"
    
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
    except Exception as e:
        print(f"    Error fetching roster: {e}")
        return []
    
    soup = BeautifulSoup(resp.text, 'html.parser')
    players = []
    
    # Parse div.sorting-team-box elements
    for box in soup.find_all('div', class_='sorting-team-box'):
        try:
            link = box.find('a', href=re.compile(r'/players/id/\d+'))
            if not link:
                continue
            
            # Player URL ID
            match = re.search(r'/players/id/(\d+)', link.get('href', ''))
            player_url_id = match.group(1) if match else None
            
            # Jersey number from h2
            h2 = box.find('h2')
            jersey = h2.get_text(strip=True) if h2 else None
            
            # Name from h3
            h3 = box.find('h3')
            full_name = h3.get_text(strip=True) if h3 else None
            name = format_player_name(remove_polish_chars(full_name))
            
            # Position from h4
            h4 = box.find('h4')
            position = remove_polish_chars(h4.get_text(strip=True)) if h4 else None
            
            if name:
                players.append({
                    'player_url_id': player_url_id,
                    'name': name,
                    'jersey_number': jersey,
                    'position': position,
                    'season': season_name
                })
        except Exception as e:
            print(f"    Error parsing player: {e}")
    
    return players

def save_team(team, cursor):
    """Insert or update a team."""
    cursor.execute("""
        SELECT id FROM teams WHERE team_url_id = ? AND season = ?
    """, (team['team_url_id'], team['season']))
    existing = cursor.fetchone()
    
    if existing:
        return existing['id']
    
    cursor.execute("""
        INSERT INTO teams (name, team_url_id, logo_url, season)
        VALUES (?, ?, ?, ?)
    """, (team['name'], team['team_url_id'], team['logo_url'], team['season']))
    return cursor.lastrowid

def save_players(team_id, players, cursor):
    """Save players for a team."""
    for p in players:
        # Check if exists by name + team_id
        cursor.execute("""
            SELECT id FROM players WHERE name = ? AND team_id = ?
        """, (p['name'], team_id))
        
        if cursor.fetchone():
            continue
        
        cursor.execute("""
            INSERT INTO players (name, team_id, position, jersey_number, season)
            VALUES (?, ?, ?, ?, ?)
        """, (p['name'], team_id, p['position'], p['jersey_number'], p['season']))

def run_scrape(season_name):
    """Scrape teams and players for one season."""
    tour_id = SEASONS.get(season_name)
    if not tour_id:
        print(f"Unknown season: {season_name}")
        return
    
    print(f"\n=== Scraping {season_name} (tour {tour_id}) ===")
    
    # 1. Scrape teams
    teams = scrape_teams(season_name, tour_id)
    print(f"Found {len(teams)} teams")
    
    if not teams:
        return
    
    conn = get_db()
    cursor = conn.cursor()
    
    # 2. Save teams and scrape/save players
    for team in teams:
        team_id = save_team(team, cursor)
        print(f"  Scraping roster for {team['name']}...")
        
        players = scrape_players(team['team_url_id'], tour_id, season_name)
        save_players(team_id, players, cursor)
        print(f"    {len(players)} players")
        
        time.sleep(0.5)  # Rate limit
    
    conn.commit()
    conn.close()
    print(f"Done {season_name}!")

def main():
    parser = argparse.ArgumentParser(description='Scrape teams & players from PlusLiga')
    parser.add_argument('--season', type=str, default='2025/2026',
                        choices=list(SEASONS.keys()),
                        help='Season to scrape')
    parser.add_argument('--all', action='store_true',
                        help='Scrape all seasons')
    args = parser.parse_args()
    
    if args.all:
        for season in SEASONS.keys():
            run_scrape(season)
    else:
        run_scrape(args.season)

if __name__ == "__main__":
    main()
