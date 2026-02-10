import requests

URL = "https://widgets.volleystation.com/play-by-play/2239299"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Referer": "https://www.plusliga.pl/"
}

try:
    print(f"Fetching {URL}...")
    response = requests.get(URL, headers=HEADERS)
    response.raise_for_status()
    
    with open("volleystation_widget.html", "w", encoding="utf-8") as f:
        f.write(response.text)
        
    print("Successfully saved to volleystation_widget.html")
    print(f"Content length: {len(response.text)}")
    
except Exception as e:
    print(f"Error: {e}")
