import requests
from bs4 import BeautifulSoup
import sqlite3
import time
import re

DB_NAME = "data/volley_fanatics.db"
BASE_URL = "https://www.plusliga.pl"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def fetch_team_roster(team_id, team_external_id):
    url = f"{BASE_URL}/teams/id/{team_external_id}.html"
    print(f"Fetching roster for team {team_external_id} from {url}...")
    
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find all player boxes
        # <div class="sorting-team-box dc-slider-item" data-playerid="...">
        player_boxes = soup.find_all('div', class_='sorting-team-box')
        
        players = []
        for box in player_boxes:
            try:
                # Name
                name_tag = box.find('h3', class_='notranslate')
                name = name_tag.get_text(strip=True) if name_tag else "Unknown"
                
                # Number
                number_tag = box.find('h2')
                number = number_tag.get_text(strip=True) if number_tag else None
                
                # Position
                position_tag = box.find('h4')
                position = position_tag.get_text(strip=True) if position_tag else None
                
                # External ID from Link
                # <a href='/players/id/671/tour/52.html'>
                link_tag = box.find('a')
                external_id = None
                if link_tag and 'href' in link_tag.attrs:
                    href = link_tag['href']
                    match = re.search(r'/players/id/(\d+)', href)
                    if match:
                        external_id = match.group(1)
                
                players.append({
                    'team_id': team_id,
                    'name': name,
                    'external_id': external_id,
                    'position': position,
                    'jersey_number': number
                })
            except Exception as e:
                print(f"Error parsing player box: {e}")
                
        return players

    except Exception as e:
        print(f"Error fetching team page: {e}")
        return []

def save_players(players):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    count = 0
    for p in players:
        try:
            # Check if player exists
            cursor.execute("SELECT id FROM players WHERE team_id = ? AND name = ?", (p['team_id'], p['name']))
            row = cursor.fetchone()
            
            if row:
                # Update
                cursor.execute("UPDATE players SET position=?, jersey_number=? WHERE id=?", 
                               (p['position'], p['jersey_number'], row['id']))
            else:
                # Insert
                cursor.execute("""
                    INSERT INTO players (team_id, name, position, jersey_number)
                    VALUES (?, ?, ?, ?)
                """, (p['team_id'], p['name'], p['position'], p['jersey_number']))
            count += 1
        except sqlite3.Error as e:
            print(f"DB Error saving player {p['name']}: {e}")
            
    conn.commit()
    conn.close()
    print(f"Saved {count} players.")

def run_scraper():
    conn = get_db_connection()
    teams = conn.execute("SELECT id, external_id, name FROM teams").fetchall()
    conn.close()
    
    print(f"Found {len(teams)} teams to process.")
    
    for team in teams:
        if not team['external_id']:
            print(f"Skipping team {team['name']} (No External ID)")
            continue
            
        players = fetch_team_roster(team['id'], team['external_id'])
        if players:
            save_players(players)
        
        time.sleep(1) # Be polite

if __name__ == "__main__":
    run_scraper()
