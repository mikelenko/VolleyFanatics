import bs4
import os

HTML_FILE = 'VolleyStationWidget.html'

def debug_html_order():
    if not os.path.exists(HTML_FILE):
        print("HTML file not found.")
        return

    with open(HTML_FILE, 'r', encoding='utf-8') as f:
        soup = bs4.BeautifulSoup(f, 'html.parser')

    # Find the first rally wrapper
    # Note: The scraper reverses wrappers, so we should look at the LAST wrapper in the file 
    # if we want the "First" rally of the match (0-0), assuming the file is Newest -> Oldest.
    # But let's just look at ANY rally and see the internal order.
    
    wrappers = soup.find_all('vsw-event-new-play-by-play')
    print(f"Found {len(wrappers)} wrappers.")
    
    if not wrappers:
        return

    # Let's pick the last one (likely the first rally of the set)
    rally = wrappers[-1].find('vsw-rally-new-play-by-play')
    if not rally:
        print("Last wrapper is not a rally.")
        # Try finding one that is
        for w in reversed(wrappers):
            if w.find('vsw-rally-new-play-by-play'):
                rally = w.find('vsw-rally-new-play-by-play')
                break
    
    if not rally:
        print("No rally found.")
        return

    print("Inspecting rows of a rally (Chronological check)...")
    rows = rally.find_all('vsw-row-new-play-by-play')
    
    for i, row in enumerate(rows):
        desc = row.select_one('.description')
        desc_text = desc.get_text(strip=True) if desc else "No Desc"
        print(f"Row {i}: {desc_text}")

if __name__ == "__main__":
    debug_html_order()
