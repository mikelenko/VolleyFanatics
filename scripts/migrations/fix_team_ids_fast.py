"""
Fix missing team external_ids and remap matches to teams.

This script:
1. Fetches team pages from plusliga.pl to get external IDs
2. Updates teams table with missing external_ids
3. Remaps matches to correct team IDs based on match page data
"""
import sqlite3
import requests
from bs4 import BeautifulSoup
import re
import time

DB_PATH = "data/volley_fanatics.db"
HEADERS = {'User-Agent': 'Mozilla/5.0'}

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def fetch_team_ids_from_match_url(match_url):
    """
    Fetch match page and extract team external IDs.
    Returns (home_ext_id, away_ext_id) or (None, None)
    """
    if not match_url:
        return None, None
    
    try:
        response = requests.get(match_url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        # Use regex directly on text (much faster than BeautifulSoup)
        # Looking for /teams/id/XX links
        matches = re.findall(r'/teams/id/(\d+)', response.text)
        
        # Get unique IDs in order (first = home, second = away)
        seen = []
        for m in matches:
            if m not in seen:
                seen.append(m)
            if len(seen) >= 2:
                break
        
        if len(seen) >= 2:
            return seen[0], seen[1]
        elif len(seen) == 1:
            return seen[0], None
        return None, None
        
    except Exception as e:
        print(f"Error fetching {match_url}: {e}")
        return None, None

def get_or_create_team(cursor, external_id):
    """Get team ID by external_id, or create placeholder."""
    cursor.execute("SELECT id FROM teams WHERE external_id = ?", (external_id,))
    row = cursor.fetchone()
    if row:
        return row['id']
    
    # Create placeholder
    cursor.execute("INSERT INTO teams (name, external_id) VALUES (?, ?)", 
                   (f"Team {external_id}", external_id))
    return cursor.lastrowid

def fix_teams_and_matches(limit=None, dry_run=False):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Find FINISHED matches missing team IDs
    sql = """
        SELECT id, external_id, match_url, home_team_id, away_team_id, season
        FROM matches 
        WHERE status = 'FINISHED'
        AND (home_team_id IS NULL OR away_team_id IS NULL)
        AND match_url IS NOT NULL AND match_url != ''
    """
    if limit:
        sql += f" LIMIT {limit}"
    
    cursor.execute(sql)
    matches = cursor.fetchall()
    
    print(f"Found {len(matches)} FINISHED matches with missing team IDs")
    
    stats = {'home_fixed': 0, 'away_fixed': 0, 'failed': 0}
    
    for i, match in enumerate(matches):
        match_id = match['id']
        match_url = match['match_url']
        
        print(f"\n[{i+1}/{len(matches)}] Match {match['external_id']} ({match['season']})")
        
        home_ext_id, away_ext_id = fetch_team_ids_from_match_url(match_url)
        
        updates = []
        params = []
        
        if match['home_team_id'] is None and home_ext_id:
            team_id = get_or_create_team(cursor, home_ext_id)
            updates.append("home_team_id = ?")
            params.append(team_id)
            stats['home_fixed'] += 1
            print(f"  Home: ext_id={home_ext_id} -> id={team_id}")
        
        if match['away_team_id'] is None and away_ext_id:
            team_id = get_or_create_team(cursor, away_ext_id)
            updates.append("away_team_id = ?")
            params.append(team_id)
            stats['away_fixed'] += 1
            print(f"  Away: ext_id={away_ext_id} -> id={team_id}")
        
        if updates:
            if not dry_run:
                sql = f"UPDATE matches SET {', '.join(updates)} WHERE id = ?"
                params.append(match_id)
                cursor.execute(sql, params)
        else:
            print("  No team IDs extracted")
            stats['failed'] += 1
        
        # Quick delay (regex is fast, don't need long wait)
        time.sleep(0.3)
    
    if not dry_run:
        conn.commit()
    
    conn.close()
    
    print(f"\n{'[DRY RUN] ' if dry_run else ''}Summary:")
    print(f"  Home teams fixed: {stats['home_fixed']}")
    print(f"  Away teams fixed: {stats['away_fixed']}")
    print(f"  Failed: {stats['failed']}")
    
    return stats

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Fix missing team IDs in matches')
    parser.add_argument('--limit', type=int, default=None, help='Limit matches to process')
    parser.add_argument('--dry-run', action='store_true', help='Do not update database')
    args = parser.parse_args()
    
    fix_teams_and_matches(limit=args.limit, dry_run=args.dry_run)
