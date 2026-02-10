import bs4
import os

HTML_FILE = 'VolleyStationWidget.html'

def verify_inference():
    if not os.path.exists(HTML_FILE):
        return

    with open(HTML_FILE, 'r', encoding='utf-8') as f:
        soup = bs4.BeautifulSoup(f, 'html.parser')

    wrappers = soup.find_all('vsw-event-new-play-by-play')
    
    print("Checking rallies with generic 'Zdobywa punkt'...")
    
    for wrapper in wrappers:
        rally = wrapper.find('vsw-rally-new-play-by-play')
        if not rally: continue
        
        rows = rally.find_all('vsw-row-new-play-by-play')
        # rows are [Summary, Start, ..., End]
        
        if not rows: continue
        
        summary_row = rows[0]
        desc_elem = summary_row.select_one('.description')
        if not desc_elem: continue
        
        desc_text = desc_elem.get_text(strip=True)
        
        if desc_text.lower() == 'zdobywa punkt':
            # It's generic. Let's look at the last row.
            last_row = rows[-1]
            last_desc = last_row.select_one('.description').get_text(strip=True)
            
            # Also check the team of the last row vs summary row
            summary_is_away = 'right' in summary_row.attrs.get('class', []) or 'right' in summary_row.attrs
            last_is_away = 'right' in last_row.attrs.get('class', []) or 'right' in last_row.attrs
            
            print(f"Summary: '{desc_text}' (Away={summary_is_away}) | Last Event: '{last_desc}' (Away={last_is_away})")
            
            # Simple heuristic check
            inferred = "Unknown"
            if 'atak' in last_desc.lower(): inferred = "Atak"
            elif 'blok' in last_desc.lower(): inferred = "Blok"
            elif 'zagrywka' in last_desc.lower() or 'as' in last_desc.lower(): inferred = "Zagrywka"
            elif 'błąd' in last_desc.lower() or 'aut' in last_desc.lower() or 'siatka' in last_desc.lower(): inferred = "Błąd przeciwnika"
            
            print(f"  -> Inferred: {inferred}")

if __name__ == "__main__":
    verify_inference()
