import json
import re

def parse_powershell_json(filename):
    with open(filename, 'rb') as f:
        content = f.read().decode('utf-16')
    
    # Extract JSON part (starts with {)
    match = re.search(r'Content\s+:\s+({.*})', content, re.DOTALL)
    if match:
        json_str = match.group(1)
        print(f"Extracted JSON length: {len(json_str)}")
        print(f"Snippet: {json_str[:200]}")
        try:
            data = json.loads(json_str)
            print(f"Successfully parsed JSON. Keys: {list(data.keys())[:5]}")
            return data
        except json.JSONDecodeError as e:
            print(f"JSON Error: {e}")
            print(f"Error context: {json_str[e.pos-20:e.pos+20]}")
            return None
    else:
        print("No JSON content found.")
        return None

if __name__ == "__main__":
    parse_powershell_json('analysis/game_list_full.json')
