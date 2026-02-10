"""
Delete matches with missing critical data and re-scrape.
This will remove matches that have:
- Missing widget_url (for FINISHED matches)
- Missing stage/phase (Unknown)
- Missing team IDs

Then the season scraper can be run to get clean data.
"""
import sqlite3
import os

DB_PATH = "data/volley_fanatics.db"

def delete_problematic_matches():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # First, get counts
    print("=== BEFORE DELETION ===")
    
    cursor.execute("SELECT COUNT(*) FROM matches")
    print(f"Total matches: {cursor.fetchone()[0]}")
    
    # Matches with problematic data (excluding Super Cup and SCHEDULED)
    cursor.execute("""
        SELECT COUNT(*) FROM matches 
        WHERE status = 'FINISHED'
        AND match_url NOT LIKE '%spcup%'
        AND (widget_url IS NULL OR widget_url = ''
             OR stage = 'Unknown' OR stage IS NULL OR stage = ''
             OR phase = 'Unknown' OR phase IS NULL OR phase = ''
             OR home_team_id IS NULL OR away_team_id IS NULL)
    """)
    problematic = cursor.fetchone()[0]
    print(f"Problematic FINISHED matches (to delete): {problematic}")
    
    # Also count SCHEDULED matches with issues (these are likely old/cancelled)
    cursor.execute("""
        SELECT COUNT(*) FROM matches 
        WHERE status != 'FINISHED'
        AND (stage = 'Unknown' OR phase = 'Unknown' 
             OR home_team_id IS NULL OR away_team_id IS NULL)
    """)
    scheduled_issues = cursor.fetchone()[0]
    print(f"Non-FINISHED matches with issues: {scheduled_issues}")
    
    # Ask for confirmation via print
    print("\n" + "="*50)
    print("Deleting problematic FINISHED matches...")
    
    # Delete events for these matches first (foreign key)
    cursor.execute("""
        DELETE FROM events WHERE match_id IN (
            SELECT id FROM matches 
            WHERE status = 'FINISHED'
            AND match_url NOT LIKE '%spcup%'
            AND (widget_url IS NULL OR widget_url = ''
                 OR stage = 'Unknown' OR stage IS NULL OR stage = ''
                 OR phase = 'Unknown' OR phase IS NULL OR phase = ''
                 OR home_team_id IS NULL OR away_team_id IS NULL)
        )
    """)
    print(f"Deleted {cursor.rowcount} events")
    
    # Delete set_lineups for these matches
    cursor.execute("""
        DELETE FROM set_lineups WHERE match_id IN (
            SELECT id FROM matches 
            WHERE status = 'FINISHED'
            AND match_url NOT LIKE '%spcup%'
            AND (widget_url IS NULL OR widget_url = ''
                 OR stage = 'Unknown' OR stage IS NULL OR stage = ''
                 OR phase = 'Unknown' OR phase IS NULL OR phase = ''
                 OR home_team_id IS NULL OR away_team_id IS NULL)
        )
    """)
    print(f"Deleted {cursor.rowcount} set_lineups")
    
    # Delete simple_rotations for these matches
    cursor.execute("""
        DELETE FROM simple_rotations WHERE match_id IN (
            SELECT id FROM matches 
            WHERE status = 'FINISHED'
            AND match_url NOT LIKE '%spcup%'
            AND (widget_url IS NULL OR widget_url = ''
                 OR stage = 'Unknown' OR stage IS NULL OR stage = ''
                 OR phase = 'Unknown' OR phase IS NULL OR phase = ''
                 OR home_team_id IS NULL OR away_team_id IS NULL)
        )
    """)
    print(f"Deleted {cursor.rowcount} simple_rotations")
    
    # Now delete the matches
    cursor.execute("""
        DELETE FROM matches 
        WHERE status = 'FINISHED'
        AND match_url NOT LIKE '%spcup%'
        AND (widget_url IS NULL OR widget_url = ''
             OR stage = 'Unknown' OR stage IS NULL OR stage = ''
             OR phase = 'Unknown' OR phase IS NULL OR phase = ''
             OR home_team_id IS NULL OR away_team_id IS NULL)
    """)
    deleted = cursor.rowcount
    print(f"Deleted {deleted} problematic matches")
    
    conn.commit()
    
    print("\n=== AFTER DELETION ===")
    cursor.execute("SELECT COUNT(*) FROM matches")
    print(f"Total matches remaining: {cursor.fetchone()[0]}")
    
    conn.close()
    
    print("\n" + "="*50)
    print("Now run the season scraper to repopulate:")
    print("  python scripts/scrapers/season_scraper.py --season 2022/2023")
    print("  python scripts/scrapers/season_scraper.py --season 2023/2024")
    print("  python scripts/scrapers/season_scraper.py --season 2024/2025")
    
    return deleted

if __name__ == "__main__":
    delete_problematic_matches()
