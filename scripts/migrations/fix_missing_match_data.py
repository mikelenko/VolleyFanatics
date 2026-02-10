"""
Migration script to fix missing match data (phase, stage, widget_url, team IDs).

This script:
1. Finds matches with missing data
2. Fetches the match page from plusliga.pl
3. Extracts phase, stage, widget_url, and team IDs from the page
4. Updates the match with correct data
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

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def fetch_match_data_from_url(match_url):
    """
    Fetch the match page and extract all available data.
    Returns a dict with: home_ext_id, away_ext_id, widget_url, phase, stage
    """
    result = {
        'home_ext_id': None,
        'away_ext_id': None,
        'widget_url': None,
        'phase': None,
        'stage': None
    }
    
    if not match_url:
        return result
    
    try:
        response = requests.get(match_url, headers=HEADERS, timeout=30)
        response.raise_for_status()
    except Exception as e:
        print(f"  Error fetching {match_url}: {e}")
        return result
    
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # 1. Extract team IDs from links
    team_links = soup.find_all('a', href=re.compile(r'/teams/id/(\d+)'))
    external_ids = []
    for link in team_links:
        match_id = re.search(r'/teams/id/(\d+)', link['href'])
        if match_id:
            ext_id = match_id.group(1)
            if ext_id not in external_ids:
                external_ids.append(ext_id)
    
    if len(external_ids) >= 2:
        result['home_ext_id'] = external_ids[0]
        result['away_ext_id'] = external_ids[1]
    elif len(external_ids) == 1:
        result['home_ext_id'] = external_ids[0]
    
    # 2. Extract widget URL from iframe
    # User found iframe at: /html/body/main/section[4]/div/div/iframe
    # Try multiple selectors
    iframe = None
    
    # Try specific location first
    main = soup.find('main')
    if main:
        # Find all iframes in main section
        iframes = main.find_all('iframe')
        for f in iframes:
            src = f.get('src', '')
            if 'volleystation' in src or 'play-by-play' in src or '/files/' in src:
                iframe = f
                break
    
    # Fallback to class selector
    if not iframe:
        iframe = soup.select_one('iframe.widget-ppp.widget-pbp')
    
    # Fallback: search all iframes
    if not iframe:
        for f in soup.find_all('iframe'):
            src = f.get('src', '')
            if 'volleystation.com' in src or 'play-by-play' in src or '/files/' in src:
                iframe = f
                break
    
    if iframe:
        src = iframe.get('src', '')
        # Extract widget ID - handle formats like:
        # ./files/2239305.html
        # https://widgets.volleystation.com/play-by-play/2239305
        match = re.search(r'(\d{6,})', src)  # Look for 6+ digit number
        if match:
            widget_id = match.group(1)
            result['widget_url'] = f"https://widgets.volleystation.com/play-by-play/{widget_id}"
    
    # 3. Extract phase/stage from breadcrumbs or page structure
    # Look for "Kolejka" in the page
    kolejka_match = re.search(r'Kolejka[:\s]*(\d+)', response.text)
    if kolejka_match:
        result['phase'] = kolejka_match.group(1)
    
    # Check if it's playoffs
    if 'play-off' in response.text.lower() or 'półfinał' in response.text.lower() or 'finał' in response.text.lower():
        result['stage'] = 'PO'
    else:
        result['stage'] = 'RS'  # Regular Season is default
    
    return result

def get_or_create_team(cursor, external_id):
    """Get team ID by external_id, or create placeholder if doesn't exist."""
    cursor.execute("SELECT id FROM teams WHERE external_id = ?", (external_id,))
    row = cursor.fetchone()
    
    if row:
        return row['id']
    
    # Create new team with placeholder name
    cursor.execute("INSERT INTO teams (name, external_id) VALUES (?, ?)", 
                   (f"Team {external_id}", external_id))
    return cursor.lastrowid

def fix_missing_match_data(limit=None, dry_run=False):
    """
    Fix matches with missing data by fetching from match URLs.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Find FINISHED matches with missing data (exclude Super Cup and scheduled matches)
    sql = """
        SELECT id, external_id, match_url, home_team_id, away_team_id, 
               widget_url, phase, stage, season
        FROM matches 
        WHERE status = 'FINISHED'
        AND (home_team_id IS NULL 
               OR away_team_id IS NULL 
               OR widget_url IS NULL OR widget_url = ''
               OR phase = 'Unknown' OR phase IS NULL OR phase = ''
               OR stage = 'Unknown' OR stage IS NULL OR stage = '')
        AND match_url IS NOT NULL AND match_url != ''
        AND match_url NOT LIKE '%spcup%'
    """
    if limit:
        sql += f" LIMIT {limit}"
    
    cursor.execute(sql)
    matches = cursor.fetchall()
    
    print(f"Found {len(matches)} FINISHED matches with missing data")
    
    stats = {
        'widget_url_fixed': 0,
        'home_team_fixed': 0,
        'away_team_fixed': 0,
        'phase_fixed': 0,
        'stage_fixed': 0,
        'failed': 0
    }
    
    for i, match in enumerate(matches):
        match_id = match['id']
        match_url = match['match_url']
        
        print(f"\n[{i+1}/{len(matches)}] Processing match {match['external_id']} ({match['season']})")
        print(f"  URL: {match_url}")
        
        data = fetch_match_data_from_url(match_url)
        
        # Build update statement
        updates = []
        params = []
        
        # Widget URL
        if (match['widget_url'] is None or match['widget_url'] == '') and data['widget_url']:
            updates.append("widget_url = ?")
            params.append(data['widget_url'])
            stats['widget_url_fixed'] += 1
            print(f"  Widget URL: {data['widget_url']}")
        
        # Home team
        if match['home_team_id'] is None and data['home_ext_id']:
            team_id = get_or_create_team(cursor, data['home_ext_id'])
            updates.append("home_team_id = ?")
            params.append(team_id)
            stats['home_team_fixed'] += 1
            print(f"  Home team: ext_id={data['home_ext_id']} -> id={team_id}")
        
        # Away team
        if match['away_team_id'] is None and data['away_ext_id']:
            team_id = get_or_create_team(cursor, data['away_ext_id'])
            updates.append("away_team_id = ?")
            params.append(team_id)
            stats['away_team_fixed'] += 1
            print(f"  Away team: ext_id={data['away_ext_id']} -> id={team_id}")
        
        # Phase
        if (match['phase'] in [None, '', 'Unknown']) and data['phase']:
            updates.append("phase = ?")
            params.append(data['phase'])
            stats['phase_fixed'] += 1
            print(f"  Phase: {data['phase']}")
        
        # Stage
        if (match['stage'] in [None, '', 'Unknown']) and data['stage']:
            updates.append("stage = ?")
            params.append(data['stage'])
            stats['stage_fixed'] += 1
            print(f"  Stage: {data['stage']}")
        
        if updates:
            if not dry_run:
                sql = f"UPDATE matches SET {', '.join(updates)} WHERE id = ?"
                params.append(match_id)
                cursor.execute(sql, params)
        else:
            print("  No data extracted")
            stats['failed'] += 1
        
        # Be nice to the server
        time.sleep(0.5)
    
    if not dry_run:
        conn.commit()
    
    conn.close()
    
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Summary:")
    print(f"  Widget URLs fixed: {stats['widget_url_fixed']}")
    print(f"  Home teams fixed: {stats['home_team_fixed']}")
    print(f"  Away teams fixed: {stats['away_team_fixed']}")
    print(f"  Phases fixed: {stats['phase_fixed']}")
    print(f"  Stages fixed: {stats['stage_fixed']}")
    print(f"  Failed: {stats['failed']}")
    
    return stats

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Fix missing match data')
    parser.add_argument('--limit', type=int, default=None, help='Limit number of matches to process')
    parser.add_argument('--dry-run', action='store_true', help='Do not update database')
    args = parser.parse_args()
    
    fix_missing_match_data(limit=args.limit, dry_run=args.dry_run)
