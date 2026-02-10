import requests

url = "https://www.plusliga.pl/teams/id/93.html"
print(f"Fetching {url}...")
try:
    response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
    response.raise_for_status()
    with open("analysis/team_page.html", "w", encoding="utf-8") as f:
        f.write(response.text)
    print("Saved to analysis/team_page.html")
except Exception as e:
    print(f"Error: {e}")
