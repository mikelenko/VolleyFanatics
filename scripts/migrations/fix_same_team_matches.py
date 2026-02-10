"""
Migration script to fix matches where home_team_id = away_team_id.
Fetches the correct teams from the match URL on plusliga.pl.
"""
import sqlite3
import requests
from bs4 import BeautifulSoup
import re
import time

DB_PATH = 'data/volley_fanatics.db'

def get_teams_from_url(url):
    """Fetch team names from match page."""
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        resp = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        # Look for team names in title or specific elements
        title = soup.find('title')
        if title:
            # Format: "Team1 vs Team2 - Sezon 2024/2025 - Mecze - PlusLiga"
            text = title.get_text()
            match = re.search(r'(.+?)\s+vs\s+(.+?)\s+-\s+Sezon', text)
            if match:
                return match.group(1).strip(), match.group(2).strip()
        
        # Alternative: look for team elements on page
        teams = soup.select('.gameresult .teamlogo')
        if len(teams) >= 2:
            # Try to get team names from image alt or nearby text
            pass
            
        return None, None
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None, None

def find_team_id(conn, team_name):
    """Find team ID by name (fuzzy match)."""
    c = conn.cursor()
    # Exact match first
    c.execute("SELECT id, name FROM teams WHERE name = ?", (team_name,))
    row = c.fetchone()
    if row:
        return row[0], row[1]
    
    # Partial match
    c.execute("SELECT id, name FROM teams WHERE name LIKE ?", (f"%{team_name}%",))
    row = c.fetchone()
    if row:
        return row[0], row[1]
    
    return None, None

def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Find all matches with same team on both sides
    c.execute("""
        SELECT m.id, m.external_id, m.match_url, t.name as current_team
        FROM matches m
        JOIN teams t ON m.home_team_id = t.id
        WHERE m.home_team_id = m.away_team_id AND m.match_url IS NOT NULL
    """)
    
    matches = c.fetchall()
    print(f"Found {len(matches)} matches to fix")
    
    fixed = 0
    for match_id, external_id, url, current_team in matches:
        print(f"\nProcessing match {external_id}: {url}")
        
        home_name, away_name = get_teams_from_url(url)
        if not home_name or not away_name:
            print(f"  Could not parse teams from URL")
            continue
            
        print(f"  Parsed: {home_name} vs {away_name}")
        
        # Find team IDs
        home_id, home_db_name = find_team_id(conn, home_name)
        away_id, away_db_name = find_team_id(conn, away_name)
        
        if not home_id:
            print(f"  Home team not found: {home_name}")
            continue
        if not away_id:
            print(f"  Away team not found: {away_name}")
            continue
            
        print(f"  Mapped to: {home_db_name} (id={home_id}) vs {away_db_name} (id={away_id})")
        
        # Update the match
        c.execute("""
            UPDATE matches SET home_team_id = ?, away_team_id = ? WHERE id = ?
        """, (home_id, away_id, match_id))
        
        fixed += 1
        time.sleep(0.5)  # Rate limiting
    
    conn.commit()
    print(f"\n\nFixed {fixed} matches")
    
    # Verify
    c.execute("SELECT COUNT(*) FROM matches WHERE home_team_id = away_team_id")
    remaining = c.fetchone()[0]
    print(f"Matches still with same team: {remaining}")
    
    conn.close()

if __name__ == "__main__":
    main()
