import bs4
import re
import sqlite3

# Mocking the HTML content since we can't fetch it live with requests here
# In a real scenario, you would use:
# response = requests.get('https://www.plusliga.pl/games/action/show/id/1104542.html#stats')
# soup = bs4.BeautifulSoup(response.content, 'html.parser')

# For demonstration, I'll use a snippet that mimics the iframe structure found by the browser agent
MOCK_HTML = """
<html>
<body>
    <div class="some-container">
        <iframe class="widget-ppp widget-pbp" src="https://widgets.volleystation.com/play-by-play/2239305?home_image=..."></iframe>
    </div>
</body>
</html>
"""

DB_PATH = 'data/volley_fanatics.db'

def get_widget_url(soup):
    """
    Extracts the VolleyStation widget URL from the match page soup.
    """
    iframe = soup.select_one('iframe.widget-ppp.widget-pbp')
    if not iframe:
        print("Iframe not found.")
        return None
    
    src = iframe.get('src')
    if not src:
        print("Src attribute not found.")
        return None
    
    print(f"Found src: {src}")
    
    # Extract ID using Regex
    # Matches digits at the end of path, before optional query params or extension
    match = re.search(r'/([0-9]+)(?:\.html|\?|$)', src)
    if match:
        widget_id = match.group(1)
        clean_url = f"https://widgets.volleystation.com/play-by-play/{widget_id}"
        return clean_url
    else:
        print("Could not extract ID from src.")
        return None

def update_match_widget_url(widget_url):
    import time
    max_retries = 5
    for attempt in range(max_retries):
        try:
            conn = sqlite3.connect(DB_PATH, timeout=10) # 10s timeout
            cursor = conn.cursor()
            
            # Update the latest match
            cursor.execute("SELECT id FROM matches ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            if row:
                match_id = row[0]
                cursor.execute("UPDATE matches SET widget_url = ? WHERE id = ?", (widget_url, match_id))
                conn.commit()
                print(f"Updated match ID {match_id} with widget_url: {widget_url}")
                conn.close()
                return
            else:
                print("No match found to update.")
                conn.close()
                return
                
        except sqlite3.OperationalError as e:
            print(f"Database locked (attempt {attempt+1}/{max_retries}): {e}")
            time.sleep(1)
            
    print("Failed to update database after retries.")

def main():
    soup = bs4.BeautifulSoup(MOCK_HTML, 'html.parser')
    widget_url = get_widget_url(soup)
    
    if widget_url:
        print(f"Constructed Widget URL: {widget_url}")
        update_match_widget_url(widget_url)

if __name__ == "__main__":
    main()
