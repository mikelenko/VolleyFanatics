"""
Re-scrape all matches with widget URLs to fix team_id and player_id after schema migration.

This script processes all matches that have a widget_url and re-scrapes them to ensure:
- Correct team_id (per-season teams)
- Correct player_id (mapped to new team_id)
- Proper serving_player_id in rotation analysis
"""
import sys
import os
import time

# Add paths
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'webapp'))

from services.scraper_service import ScraperService
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data', 'volley_fanatics.db')

def get_matches_to_rescrape():
    """Get all matches that have widget_url and need re-scraping."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    c.execute("""
        SELECT m.match_url_id as external_id, m.season, 
               t1.name as home_team, t2.name as away_team,
               (SELECT COUNT(*) FROM events WHERE match_id = m.match_id) as event_count
        FROM matches m
        LEFT JOIN teams t1 ON m.home_team_id = t1.team_id
        LEFT JOIN teams t2 ON m.away_team_id = t2.team_id
        WHERE m.widget_url IS NOT NULL 
        AND m.widget_url != ''
        ORDER BY m.match_id DESC
    """)
    
    matches = [dict(row) for row in c.fetchall()]
    conn.close()
    return matches

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Re-scrape all matches to fix team_id/player_id')
    parser.add_argument('--limit', type=int, default=None, help='Limit number of matches to process')
    parser.add_argument('--delay', type=int, default=2, help='Delay between matches in seconds (default: 2)')
    parser.add_argument('--season', type=str, default=None, help='Only re-scrape specific season')
    args = parser.parse_args()
    
    matches = get_matches_to_rescrape()
    
    # Filter by season if specified
    if args.season:
        matches = [m for m in matches if m['season'] == args.season]
    
    # Apply limit
    if args.limit:
        matches = matches[:args.limit]
    
    print(f"Found {len(matches)} matches to re-scrape")
    print("=" * 60)
    
    success_count = 0
    error_count = 0
    
    for i, match in enumerate(matches):
        ext_id = match['external_id']
        season = match['season']
        home = match['home_team']
        away = match['away_team']
        old_events = match['event_count']
        
        print(f"\n[{i+1}/{len(matches)}] Match {ext_id} ({season})")
        print(f"  {home} vs {away}")
        print(f"  Old events: {old_events}")
        
        try:
            result = ScraperService.run_match_scrape(ext_id)
            
            if result['status'] == 'success':
                print(f"  [OK] Success: {result['events_count']} events, {result['lineups_count']} lineups, {result['sets_scraped']} sets")
                success_count += 1
            else:
                print(f"  [FAIL] Failed: {result}")
                error_count += 1
                
        except Exception as e:
            print(f"  [ERROR] Error: {e}")
            error_count += 1
        
        # Progress summary every 10 matches
        if (i + 1) % 10 == 0:
            print("\n" + "=" * 60)
            print(f"Progress: {i+1}/{len(matches)} - Success: {success_count}, Errors: {error_count}")
            print("=" * 60)
        
        # Delay between matches
        if i < len(matches) - 1:
            time.sleep(args.delay)
    
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)
    print(f"Total processed: {len(matches)}")
    print(f"[OK] Success: {success_count}")
    print(f"[FAIL] Errors: {error_count}")
    print(f"Success rate: {success_count/len(matches)*100:.1f}%")

if __name__ == "__main__":
    main()
