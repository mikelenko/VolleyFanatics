"""
Migration script to fix missing team IDs in matches.

This script:
1. Finds matches with missing home_team_id or away_team_id
2. Fetches the match page from plusliga.pl
3. Extracts team external IDs from the page
4. Updates the match with correct team IDs
"""
import sqlite3
import requests
from bs4 import BeautifulSoup
import re
import time
import os
import sys

# Add parent directories for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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

def fetch_team_ids_from_match_url(match_url):
    """
    Fetch the match page and extract team external IDs.
    Returns (home_ext_id, away_ext_id) or (None, None) on failure.
    """
    if not match_url:
        return None, None
    
    try:
        response = requests.get(match_url, timeout=30)
        response.raise_for_status()
    except Exception as e:
        print(f"  Error fetching {match_url}: {e}")
        return None, None
    
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Find all team links
    team_links = soup.find_all('a', href=re.compile(r'/teams/id/(\d+)'))
    
    external_ids = []
    for link in team_links:
        match = re.search(r'/teams/id/(\d+)', link['href'])
        if match:
            ext_id = match.group(1)
            if ext_id not in external_ids:
                external_ids.append(ext_id)
    
    if len(external_ids) >= 2:
        # First team found is usually home, second is away
        return external_ids[0], external_ids[1]
    elif len(external_ids) == 1:
        return external_ids[0], None
    else:
        return None, None

def get_or_create_team(cursor, external_id, name=None):
    """Get team ID by external_id, or create if doesn't exist."""
    cursor.execute("SELECT id FROM teams WHERE external_id = ?", (external_id,))
    row = cursor.fetchone()
    
    if row:
        return row['id']
    
    # Create new team
    if name:
        cursor.execute("INSERT INTO teams (name, external_id) VALUES (?, ?)", (name, external_id))
    else:
        cursor.execute("INSERT INTO teams (name, external_id) VALUES (?, ?)", (f"Team {external_id}", external_id))
    
    return cursor.lastrowid

def fix_missing_team_ids(limit=None, dry_run=False):
    """
    Fix matches with missing team IDs by fetching data from match URLs.
    
    Args:
        limit: Maximum number of matches to process (None = all)
        dry_run: If True, don't actually update the database
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Find matches with missing team IDs that have a match_url
    sql = """
        SELECT id, external_id, match_url, home_team_id, away_team_id, season
        FROM matches 
        WHERE (home_team_id IS NULL OR away_team_id IS NULL) 
        AND match_url IS NOT NULL
    """
    if limit:
        sql += f" LIMIT {limit}"
    
    cursor.execute(sql)
    matches = cursor.fetchall()
    
    print(f"Found {len(matches)} matches with missing team IDs")
    
    updated = 0
    failed = 0
    
    for i, match in enumerate(matches):
        match_id = match['id']
        match_url = match['match_url']
        current_home = match['home_team_id']
        current_away = match['away_team_id']
        
        print(f"\n[{i+1}/{len(matches)}] Processing match {match['external_id']} ({match['season']})")
        print(f"  URL: {match_url}")
        
        home_ext_id, away_ext_id = fetch_team_ids_from_match_url(match_url)
        
        if not home_ext_id and not away_ext_id:
            print("  Failed to extract team IDs")
            failed += 1
            continue
        
        # Get internal team IDs
        new_home_id = None
        new_away_id = None
        
        if home_ext_id and current_home is None:
            new_home_id = get_or_create_team(cursor, home_ext_id)
            print(f"  Home team: external_id={home_ext_id} -> id={new_home_id}")
        
        if away_ext_id and current_away is None:
            new_away_id = get_or_create_team(cursor, away_ext_id)
            print(f"  Away team: external_id={away_ext_id} -> id={new_away_id}")
        
        # Update match
        if not dry_run:
            updates = []
            params = []
            
            if new_home_id:
                updates.append("home_team_id = ?")
                params.append(new_home_id)
            
            if new_away_id:
                updates.append("away_team_id = ?")
                params.append(new_away_id)
            
            if updates:
                sql = f"UPDATE matches SET {', '.join(updates)} WHERE id = ?"
                params.append(match_id)
                cursor.execute(sql, params)
                updated += 1
        else:
            updated += 1
        
        # Be nice to the server
        time.sleep(0.5)
    
    if not dry_run:
        conn.commit()
    
    conn.close()
    
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Summary:")
    print(f"  Updated: {updated}")
    print(f"  Failed: {failed}")
    
    return updated, failed

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Fix missing team IDs in matches')
    parser.add_argument('--limit', type=int, default=None, help='Limit number of matches to process')
    parser.add_argument('--dry-run', action='store_true', help='Do not update database')
    args = parser.parse_args()
    
    fix_missing_team_ids(limit=args.limit, dry_run=args.dry_run)
