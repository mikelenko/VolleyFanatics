import requests
from bs4 import BeautifulSoup
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def debug_scraper():
    # URL for Aluron CMC Warta Zawiercie (ID 2)
    url = "https://www.plusliga.pl/teams/id/2.html" 
    print(f"Fetching {url}...")
    response = requests.get(url)
    soup = BeautifulSoup(response.text, 'html.parser')
    
    boxes = soup.find_all('div', class_='sorting-team-box')
    print(f"Found {len(boxes)} boxes.")
    
    if boxes:
        print("First box HTML:")
        print(boxes[0].prettify())

if __name__ == "__main__":
    debug_scraper()
