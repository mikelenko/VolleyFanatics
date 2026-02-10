import requests
import json

def fetch_json(url, filename):
    print(f"Fetching {url}...")
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        data = response.json()
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        print(f"Saved to {filename}")
        return data
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None

if __name__ == "__main__":
    # Fetch gameList
    game_list = fetch_json("https://www.plusliga.pl/ajax/gameList", "analysis/game_list_clean.json")
    if game_list:
        print(f"GameList Keys: {list(game_list.keys())[:5]}")
        # Check for g- keys
        g_keys = [k for k in game_list.keys() if k.startswith('g-')]
        print(f"Found {len(g_keys)} game keys.")
        if g_keys:
            print("Sample Game Data:")
            print(json.dumps(game_list[g_keys[0]], indent=2)[:500])

    # Fetch messageComponent (using known working params)
    # component=messageComponent&message-id=67851&message-type=liveCoverage&account-id=1
    msg_url = "https://www.plusliga.pl/ajax/componentsApi?lang=pl&component=messageComponent&message-id=67851&message-type=liveCoverage&account-id=1"
    fetch_json(msg_url, "analysis/message_clean.json")
