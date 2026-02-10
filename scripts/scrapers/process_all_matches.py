import sqlite3
import time
import sys
import os

import sqlite3
import time
import sys
import os

# Imports from same directory
try:
    from scrape_all_sets_selenium import scrape_sets
    from scrape_widget import save_to_db
except ImportError as e:
    print(f"Error importing scrapers: {e}")
    sys.exit(1)

# Adjust DB path since we are now in scripts/scrapers
# DB is at ../../data/volley_fanatics.db
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'volley_fanatics.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def main():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Select matches with widget_url
    cursor.execute("""
        SELECT id, widget_url, external_id 
        FROM matches 
        WHERE widget_url IS NOT NULL 
          AND widget_url != ''
          AND status = 'FINISHED'
    """)
    
    matches = cursor.fetchall()
    print(f"Found {len(matches)} matches with widget URLs.")
    
    for row in matches:
        match_id = row['id']
        widget_url = row['widget_url']
        ext_id = row['external_id']
        
        print(f"\nProcessing Match ID {match_id} (Ext: {ext_id})...")
        print(f"URL: {widget_url}")
        
        # Check if events already exist
        cursor.execute("SELECT COUNT(*) FROM events WHERE match_id = ?", (match_id,))
        if cursor.fetchone()[0] > 0:
            print("Events already exist. Skipping.")
            continue

        try:
            match_info, all_events = scrape_sets(widget_url)
            
            if match_info and all_events:
                print(f"Saving {len(all_events)} events...")
                save_to_db(match_info, all_events, match_id=match_id)
            else:
                print("No data extracted.")
                
        except Exception as e:
            print(f"Error processing match {match_id}: {e}")
            
        # Sleep to avoid rate limiting
        time.sleep(2)
        
    conn.close()
    print("\nAll matches processed.")

if __name__ == "__main__":
    main()
