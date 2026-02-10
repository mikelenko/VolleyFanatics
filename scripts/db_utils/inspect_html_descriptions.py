import bs4
import os

HTML_FILE = 'VolleyStationWidget.html'

def inspect_descriptions():
    if not os.path.exists(HTML_FILE):
        print("HTML file not found.")
        return

    with open(HTML_FILE, 'r', encoding='utf-8') as f:
        soup = bs4.BeautifulSoup(f, 'html.parser')

    wrappers = soup.find_all('vsw-event-new-play-by-play')
    
    print("Inspecting 'Zdobywa punkt' rows...")
    
    count = 0
    for wrapper in wrappers:
        rally = wrapper.find('vsw-rally-new-play-by-play')
        if not rally: continue
        
        rows = rally.find_all('vsw-row-new-play-by-play')
        for row in rows:
            desc_elem = row.select_one('.description')
            if not desc_elem: continue
            
            desc_text = desc_elem.get_text(strip=True)
            
            if 'zdobywa punkt' in desc_text.lower():
                # Check which team
                is_away = 'right' in row.attrs.get('class', []) or 'right' in row.attrs
                team_side = 'AWAY' if is_away else 'HOME'
                
                # Print the full HTML of the description element to see if there are hidden parts
                print(f"[{team_side}] Text: '{desc_text}' | HTML: {desc_elem}")
                count += 1
                if count >= 10: return

if __name__ == "__main__":
    inspect_descriptions()
