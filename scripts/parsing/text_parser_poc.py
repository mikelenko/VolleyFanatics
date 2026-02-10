import re
import json
import sqlite3
import difflib

DB_NAME = "data/volley_fanatics.db"

class VolleyballTextParser:
    def __init__(self):
        self.players = self.load_players()
        # Regex patterns for Polish volleyball commentary
        # We use non-capturing groups (?:...) for optional phrases like "ze środka" (from middle)
        self.patterns = [
            # Action: ACE
            (r"(?i)as serwisowy\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ACE"),
            (r"(?i)punktowa zagrywka\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ACE"),
            
            # Action: SERVICE ERROR
            (r"(?i)zepsuta zagrywka\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "SERVICE_ERROR"),
            (r"(?i)błąd na zagrywce\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "SERVICE_ERROR"),
            (r"(?i)autowa zagrywka\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "SERVICE_ERROR"),
            
            # Action: ATTACK KILL
            # Handle "ze środka" (from middle), "z lewego" (from left), etc.
            (r"(?i)skuteczny atak(?: (?:ze|z) \w+)?\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_KILL"),
            (r"(?i)kończy(?: ten set)?\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_KILL"),
            (r"(?i)punktowy atak\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_KILL"),
            
            # Action: ATTACK ERROR
            (r"(?i)autowy atak\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_ERROR"),
            (r"(?i)atak w aut\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_ERROR"),
            (r"(?i)zablokowany\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "ATTACK_BLOCKED"),
            
            # Action: BLOCK
            (r"(?i)blok\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "BLOCK_KILL"),
            (r"(?i)punktowy blok\s+(?P<player>[A-ZŁŚŻŹĆŃÓĄĘ][\w\s]+)", "BLOCK_KILL"),
            
            # Result: POINT
            (r"(?i)punkt dla\s+(?P<team>[\w\s]+)", "POINT_AWARDED"),
        ]

    def load_players(self):
        try:
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            players = conn.execute("SELECT id, name, team_id FROM players").fetchall()
            conn.close()
            # Create a list of names for matching
            return [dict(p) for p in players]
        except Exception as e:
            print(f"Error loading players: {e}")
            return []

    def normalize_name(self, raw_name):
        # Simple fuzzy match against loaded players
        # We look for the best match in self.players
        # This handles "Leona" -> "Leon", "Bieńka" -> "Bieniek"
        if not self.players:
            return raw_name, None

        # Extract just the last name if possible, or full name
        # Polish commentary often uses just Last Name (e.g. "Leon")
        # But DB has "Wilfredo Leon Venero" or "Bartłomiej Lipiński"
        
        best_match = None
        highest_ratio = 0.0
        
        raw_name_lower = raw_name.lower()
        
        for p in self.players:
            db_name = p['name']
            # Check if raw_name is a substring of db_name (e.g. "Leon" in "Wilfredo Leon")
            if raw_name_lower in db_name.lower():
                 # Boost score for substring match
                 ratio = 0.9
                 if len(raw_name) > len(db_name) * 0.8: # Close length
                     ratio = 0.95
            else:
                ratio = difflib.SequenceMatcher(None, raw_name_lower, db_name.lower()).ratio()
            
            if ratio > highest_ratio:
                highest_ratio = ratio
                best_match = p

        # Threshold
        if highest_ratio > 0.6:
            return best_match['name'], best_match['id']
        
        return raw_name, None

    def parse(self, text):
        events = []
        text = text.strip()
        
        for pattern, action_type in self.patterns:
            match = re.search(pattern, text)
            if match:
                event = {
                    'action_type': action_type,
                    'raw_text': text
                }
                
                if 'player' in match.groupdict():
                    raw_player = match.group('player').strip()
                    norm_name, player_id = self.normalize_name(raw_player)
                    event['player_name'] = norm_name
                    event['player_id'] = player_id
                    
                if 'team' in match.groupdict():
                    event['team_name'] = match.group('team').strip()
                
                events.append(event)
                
        return events

if __name__ == "__main__":
    parser = VolleyballTextParser()
    print(f"Loaded {len(parser.players)} players.")
    
    # Mock Data (Polish Commentary)
    samples = [
        "As serwisowy Leona!", # Should match Leon
        "Skuteczny atak ze środka Bieńka.", # Should match Bieniek
        "Zepsuta zagrywka Kaczmarka.", # Should match Kaczmarek
        "Autowy atak Śliwki.", # Should match Śliwka
        "Blok! Punkt dla ZAKSY.",
        "Kończy ten set Kurek." # Should match Kurek
    ]
    
    print("Testing Parser on Mock Data:")
    for sample in samples:
        results = parser.parse(sample)
        print(f"Text: '{sample}'")
        if results:
            for res in results:
                print(f"  -> Detected: {res['action_type']} (Player: {res.get('player_name', 'N/A')} [ID: {res.get('player_id')}])")
        else:
            print("  -> No match found.")
        print("-" * 20)
