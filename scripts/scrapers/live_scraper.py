import requests
import json
import sqlite3
import time
import re
from datetime import datetime

DB_NAME = "data/volley_fanatics.db"
MATCH_ID = "1104539" # Example match ID (Completed)
# MATCH_ID = "1104623" # Another match

# API Endpoints
GAME_LIST_URL = "https://www.plusliga.pl/ajax/gameList"
COMPONENTS_API_URL = "https://www.plusliga.pl/ajax/componentsApi"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def fetch_game_state(match_id):
    try:
        response = requests.get(GAME_LIST_URL, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        data = response.json()
        
        # Key format: g-{match_id}
        key = f"g-{match_id}"
        if key in data:
            return data[key]
        else:
            print(f"Match {match_id} not found in gameList.")
            return None
    except Exception as e:
        print(f"Error fetching game state: {e}")
        return None

def fetch_live_messages(match_id):
    # Note: simpleMessageListComponent doesn't seem to take match_id directly?
    # It might be context-dependent (cookies?) or we need to find how to filter by match.
    # For now, we use the generic call, but this might return messages for ALL matches or just the main page?
    # Actually, on a match page, the component is likely initialized with a context.
    # But via direct API call, we might need a parameter.
    # Let's try passing 'gameId' or similar if possible.
    # Based on analysis, we only saw accountId.
    
    # For this PoC, we'll just fetch the list and see if we can filter or if it's global.
    params = {
        'lang': 'pl',
        'component': 'simpleMessageListComponent',
        'messageType': 'liveCoverage',
        'accountId': '1'
    }
    try:
        response = requests.get(COMPONENTS_API_URL, params=params, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        data = response.json()
        return data.get('idList', [])
    except Exception as e:
        print(f"Error fetching messages: {e}")
        return []

def fetch_message_content(message_id):
    params = {
        'lang': 'pl',
        'component': 'messageComponent',
        'message-id': message_id,
        'message-type': 'liveCoverage',
        'account-id': '1'
    }
    try:
        response = requests.get(COMPONENTS_API_URL, params=params, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        data = response.json()
        return data
    except Exception as e:
        print(f"Error fetching message {message_id}: {e}")
        return None

def save_event(match_id, message_data):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Map message data to event table
    # This is a heuristic mapping since we don't have granular PBP
    external_id = str(message_data.get('messageId'))
    description = message_data.get('messageTitle', '') + "\n" + message_data.get('messageSummary', '')
    event_type = "COMMENTARY" # Placeholder
    timestamp = datetime.now() # Should parse messageDate if available
    
    if message_data.get('messageDate'):
        try:
            timestamp = datetime.strptime(message_data['messageDate'], "%Y-%m-%d %H:%M:%S")
        except:
            pass

    cursor.execute("""
        INSERT INTO events (match_id, external_id, action_type, description, timestamp)
        VALUES ((SELECT id FROM matches WHERE external_id = ?), ?, ?, ?, ?)
        ON CONFLICT(external_id) DO NOTHING
    """, (match_id, external_id, event_type, description, timestamp))
    
    conn.commit()
    conn.close()
    print(f"Saved event {external_id}")

def run_scraper():
    print(f"Starting Live Scraper for Match {MATCH_ID}...")
    
    # 1. Fetch Game State (Snapshot)
    game_state = fetch_game_state(MATCH_ID)
    if game_state:
        print(f"Match Status: {game_state['classes']['status']}")
        print(f"Score: {game_state['content']['setsTeamA']} - {game_state['content']['setsTeamB']}")
        # Update match score in DB (omitted for brevity in PoC)
        
    # 2. Fetch Live Messages (Delta)
    message_ids = fetch_live_messages(MATCH_ID)
    print(f"Found {len(message_ids)} messages.")
    
    for msg_id in message_ids:
        content = fetch_message_content(msg_id)
        if content:
            # print(f"Message {msg_id}: {content.get('messageTitle')}")
            save_event(MATCH_ID, content)
            
if __name__ == "__main__":
    run_scraper()
