"""
Optimized widget URL fetcher - uses regex instead of BeautifulSoup
and concurrent processing for speed.
"""
import sqlite3
import requests
import re
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

# Database Path
DB_PATH = 'data/volley_fanatics.db'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}

# Regex to find widget URL directly in HTML - much faster than BeautifulSoup
WIDGET_PATTERN = re.compile(r'widgets\.volleystation\.com/play-by-play/(\d+)|/files/(\d{6,})\.html')

def get_widget_url_fast(ext_id):
    """
    Fetch match page and extract widget URL using regex.
    Returns (ext_id, widget_url) or (ext_id, None) on failure.
    """
    url = f"https://www.plusliga.pl/games/action/show/id/{ext_id}.html"
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        
        # Use regex on raw HTML - much faster than parsing
        match = WIDGET_PATTERN.search(response.text)
        if match:
            widget_id = match.group(1) or match.group(2)
            return (ext_id, f"https://widgets.volleystation.com/play-by-play/{widget_id}")
        return (ext_id, None)
    except Exception as e:
        return (ext_id, None)

def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get matches without widget_url
    cursor.execute("""
        SELECT match_url_id FROM matches 
        WHERE (widget_url IS NULL OR widget_url = '')
          AND status = 'FINISHED'
          AND match_url_id IS NOT NULL
    """)
    
    to_fetch = [row['match_url_id'] for row in cursor.fetchall()]
    print(f"Found {len(to_fetch)} matches to fetch widget URLs")
    
    if not to_fetch:
        print("Nothing to do!")
        return
    
    # Process in parallel with 10 workers
    updated = 0
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(get_widget_url_fast, ext_id): ext_id for ext_id in to_fetch}
        
        for i, future in enumerate(as_completed(futures)):
            ext_id, widget_url = future.result()
            if widget_url:
                cursor.execute(
                    "UPDATE matches SET widget_url = ? WHERE match_url_id = ?",
                    (widget_url, ext_id)
                )
                updated += 1
            
            if (i + 1) % 50 == 0:
                print(f"Progress: {i+1}/{len(to_fetch)} ({updated} found)")
                conn.commit()
    
    conn.commit()
    conn.close()
    print(f"\nDone! Updated {updated}/{len(to_fetch)} matches with widget URLs")

if __name__ == "__main__":
    main()
