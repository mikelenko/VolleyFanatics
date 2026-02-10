"""
Scraper for teams from plusliga.pl/statsTeams.html

This scrapes the official team list page which has:
- All teams for a given season
- external_id from the URL
- Logo URLs
- Full team names
"""
import requests
from bs4 import BeautifulSoup
import sqlite3
import re
import argparse
import os
import sys
import io

# Force UTF-8 encoding for stdout and stderr
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

# Season tour IDs (same as season_scraper.py)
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

def get_db_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30)  # 30 second timeout for locked DB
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

def scrape_teams(season_name, tour_id):
    """
    Scrape teams from plusliga.pl/statsTeams.html
    
    Returns list of team dicts with: external_id, name, logo_url
    """
    url = f"https://www.plusliga.pl/statsTeams/tournament_1/{tour_id}.html"
    print(f"Fetching teams from: {url}")
    
    try:
        response = requests.get(url)
        response.raise_for_status()
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return []
    
    soup = BeautifulSoup(response.text, 'html.parser')
    teams = []
    
    # Find all team boxes
    team_boxes = soup.find_all('article', class_='team-box')
    print(f"Found {len(team_boxes)} team boxes")
    
    for box in team_boxes:
        try:
            # Find the link with team ID
            # Pattern: /statsTeams/type/teams/id/{EXTERNAL_ID}/tournament_1/{TOUR_ID}.html
            link = box.find('a', href=re.compile(r'/statsTeams/type/teams/id/\d+'))
            if not link:
                # Try alternative pattern without type/teams
                link = box.find('a', href=re.compile(r'/statsTeams.*?/id/\d+'))
            
            if not link:
                continue
                
            href = link.get('href', '')
            
            # Extract external_id from URL
            id_match = re.search(r'/id/(\d+)', href)
            if not id_match:
                continue
            external_id = id_match.group(1)
            
            # Get team name from h6 > a or from img alt
            name = None
            h6 = box.find('h6')
            if h6:
                name_link = h6.find('a')
                if name_link:
                    name = remove_polish_chars(name_link.get_text(strip=True))
            
            if not name:
                # Fallback to img alt
                img = box.find('img')
                if img:
                    name = remove_polish_chars(img.get('alt', ''))
            
            if not name:
                continue
            
            # Get logo URL
            logo_url = None
            img = box.find('img', class_='img-responsive')
            if img:
                logo_src = img.get('src', '')
                if logo_src:
                    if logo_src.startswith('http'):
                        logo_url = logo_src
                    else:
                        logo_url = f"https://www.plusliga.pl{logo_src}"
            
            teams.append({
                'external_id': external_id,
                'name': name,
                'logo_url': logo_url,
                'season': season_name
            })
            
            print(f"  Found team: {name} (ID: {external_id})")
            
        except Exception as e:
            print(f"Error parsing team box: {e}")
            continue
    
    return teams

def save_teams(teams):
    """
    Save teams to database.
    
    Each (external_id, season) pair gets its own entry.
    This allows same club to have different names in different seasons.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    inserted = 0
    updated = 0
    skipped = 0
    
    for team in teams:
        # Check if team exists by (external_id, season) pair
        cursor.execute(
            "SELECT id, name, logo_url FROM teams WHERE external_id = ? AND season = ?", 
            (team['external_id'], team['season'])
        )
        existing = cursor.fetchone()
        
        if existing:
            # Update logo_url if missing
            if existing['logo_url'] is None and team['logo_url']:
                cursor.execute("""
                    UPDATE teams SET logo_url = ?
                    WHERE external_id = ? AND season = ?
                """, (team['logo_url'], team['external_id'], team['season']))
                updated += 1
                print(f"  Updated logo: {existing['name']} ({team['season']})")
            else:
                skipped += 1
        else:
            # Insert new team for this season
            cursor.execute("""
                INSERT INTO teams (name, external_id, logo_url, season)
                VALUES (?, ?, ?, ?)
            """, (team['name'], team['external_id'], team['logo_url'], team['season']))
            inserted += 1
            print(f"  Inserted: {team['name']} ({team['season']})")
    
    conn.commit()
    conn.close()
    
    print(f"\nSaved teams: {inserted} inserted, {updated} updated, {skipped} skipped")
    return inserted, updated

def main():
    parser = argparse.ArgumentParser(description='Scrape teams from PlusLiga statsTeams page')
    parser.add_argument('--season', type=str, default='2025/2026',
                        choices=list(SEASONS.keys()),
                        help='Season to scrape (default: 2025/2026)')
    parser.add_argument('--all-seasons', action='store_true',
                        help='Scrape teams from all available seasons')
    args = parser.parse_args()
    
    if args.all_seasons:
        # Scrape all seasons - each season gets its own team entries
        all_teams = []
        for season_name, tour_id in SEASONS.items():
            print(f"\n=== Scraping season {season_name} ===")
            teams = scrape_teams(season_name, tour_id)
            all_teams.extend(teams)
        
        # No deduplication - save all teams per season
        print(f"\n=== Found {len(all_teams)} teams across all seasons ===")
        save_teams(all_teams)
    else:
        season_name = args.season
        tour_id = SEASONS.get(season_name)
        
        if not tour_id:
            print(f"Unknown season: {season_name}")
            return
        
        print(f"Scraping teams for season: {season_name} (tour_id: {tour_id})")
        teams = scrape_teams(season_name, tour_id)
        
        if teams:
            save_teams(teams)
        else:
            print("No teams found!")

if __name__ == "__main__":
    main()
