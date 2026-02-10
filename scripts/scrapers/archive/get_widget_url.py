import bs4
import re

def get_widget_url(soup):
    """
    Extracts the VolleyStation widget URL from the PlusLiga match page soup.
    
    Args:
        soup (bs4.BeautifulSoup): The parsed HTML of the match page.
        
    Returns:
        str: The full URL to the VolleyStation widget (e.g., https://widgets.volleystation.com/play-by-play/123456),
             or None if not found.
    """
    # 1. Find the iframe with specific classes
    iframe = soup.select_one('iframe.widget-ppp.widget-pbp')
    if not iframe:
        # Fallback: try searching by src pattern if classes change
        iframe = soup.find('iframe', src=re.compile(r'widgets\.volleystation\.com'))
        
    if not iframe:
        return None
    
    src = iframe.get('src')
    if not src:
        return None
    
    # 2. Extract the ID using Regex
    # Matches digits at the end of path, before optional query params or extension
    # Example src: ./files/2239305.html or https://widgets.volleystation.com/play-by-play/2239305?home_image=...
    match = re.search(r'/([0-9]+)(?:\.html|\?|$)', src)
    
    if match:
        widget_id = match.group(1)
        # 3. Construct the clean public URL
        clean_url = f"https://widgets.volleystation.com/play-by-play/{widget_id}"
        return clean_url
    
    return None

# Example usage:
# if __name__ == "__main__":
#     import requests
#     url = "https://www.plusliga.pl/games/action/show/id/1104542.html#stats"
#     response = requests.get(url)
#     soup = bs4.BeautifulSoup(response.content, 'html.parser')
#     widget_url = get_widget_url(soup)
#     print(f"Widget URL: {widget_url}")
