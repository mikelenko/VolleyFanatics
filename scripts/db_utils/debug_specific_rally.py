import bs4
import os

HTML_FILE = 'VolleyStationWidget.html'

def debug_specific_rally():
    if not os.path.exists(HTML_FILE):
        return

    with open(HTML_FILE, 'r', encoding='utf-8') as f:
        soup = bs4.BeautifulSoup(f, 'html.parser')

    wrappers = soup.find_all('vsw-event-new-play-by-play')
    
    for wrapper in wrappers:
        rally = wrapper.find('vsw-rally-new-play-by-play')
        if not rally: continue
        
        rows = rally.find_all('vsw-row-new-play-by-play')
        if not rows: continue
        
        first_desc = rows[0].select_one('.description').get_text(strip=True)
        
        if first_desc.lower() == 'zdobywa punkt':
            print(f"--- Found Rally with Generic Start ---")
            for i, row in enumerate(rows):
                desc = row.select_one('.description').get_text(strip=True)
                is_away = 'right' in row.attrs.get('class', []) or 'right' in row.attrs
                team = "AWAY" if is_away else "HOME"
                print(f"Row {i}: [{team}] {desc}")
            
            # Stop after finding one
            break

if __name__ == "__main__":
    debug_specific_rally()
