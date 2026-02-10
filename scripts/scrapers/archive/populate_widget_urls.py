import sqlite3
import requests
import bs4
import re
import time
import os

# Database Path
DB_PATH = 'data/volley_fanatics.db'

# Use a real user-agent to avoid 403s
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_widget_url_from_page(url):
    try:
        print(f"Fetching {url}...")
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        soup = bs4.BeautifulSoup(response.content, 'html.parser')
        
        iframe = None
        
        # Try main section first (user confirmed: /html/body/main/section[4]/div/div/iframe)
        main = soup.find('main')
        if main:
            for f in main.find_all('iframe'):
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
                if 'widgets.volleystation.com' in src or '/files/' in src:
                    iframe = f
                    break
        
        if iframe:
            src = iframe.get('src', '')
            # Extract widget ID - handle formats:
            # - https://widgets.volleystation.com/play-by-play/2239305?...
            # - ./files/2239305.html
            match = re.search(r'(\d{6,})', src)  # Look for 6+ digit number
            if match:
                widget_id = match.group(1)
                return f"https://widgets.volleystation.com/play-by-play/{widget_id}"
            else:
                print(f"Found iframe but could not parse ID from src: {src}")
                return None
        else:
            print("No widget iframe found on page.")
            return None
            
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None

def main():
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Select matches that have NO widget_url
    cursor.execute("""
        SELECT id, match_url, external_id 
        FROM matches 
        WHERE (widget_url IS NULL OR widget_url = '')
          AND status = 'FINISHED'
    """)
    
    matches_to_update = cursor.fetchall()
    print(f"Found {len(matches_to_update)} matches to update.")
    
    updated_count = 0
    
    for row in matches_to_update:
        match_id = row['id']
        match_url = row['match_url']
        ext_id = row['external_id']
        
        if not match_url:
            if ext_id:
                # Construct URL
                # Heuristic: Most matches are at /games/action/show/id/{id}.html
                # Some might be /spcup/id/... but we can try the standard one first.
                match_url = f"https://www.plusliga.pl/games/action/show/id/{ext_id}.html"
                print(f"Constructed URL for {ext_id}: {match_url}")
            else:
                print(f"Skipping match {match_id} (No URL and No External ID)")
                continue
        
        print(f"\nProcessing Match ID {match_id} (Ext: {ext_id})")
        
        widget_url = get_widget_url_from_page(match_url)
        
        if widget_url:
            print(f"Found Widget URL: {widget_url}")
            # Update both widget_url and match_url (if it was missing)
            cursor.execute("UPDATE matches SET widget_url = ?, match_url = ? WHERE id = ?", (widget_url, match_url, match_id))
            conn.commit()
            updated_count += 1
        else:
            print("Skipping update (No widget found).")
            
        # Be nice to the server
        time.sleep(1)
        
    print(f"\nDone. Updated {updated_count} matches.")
    conn.close()

if __name__ == "__main__":
    main()
