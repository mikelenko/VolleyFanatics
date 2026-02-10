import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Stats by branch
STATS = {
    'LMD6Mt_dlLRh9QUsBowc-2':  {'Pt': 14.8, 'Play': 69.7, 'ErrBlk': 15.5}, # Negative
    'LMD6Mt_dlLRh9QUsBowc-15': {'Pt': 17.2, 'Play': 66.0, 'ErrBlk': 16.8}, # 3M
    'LMD6Mt_dlLRh9QUsBowc-18': {'Pt': 16.9, 'Play': 67.1, 'ErrBlk': 16.0}, # Positive
    'LMD6Mt_dlLRh9QUsBowc-20': {'Pt': 17.4, 'Play': 65.1, 'ErrBlk': 17.4}, # Perfect
}

def update_reattack_specifics():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    # Logic: Find the Asekuracja nodes (identified by ID in previous specific script `add_cover_nodes.py`).
    # Wait, `add_cover_nodes.py` created new nodes `{id}_cover`.
    # And `add_reattack_nodes.py` created `{id}_cover_reattack`.
    # So we can target `{id}_cover_reattack`.
    
    count = 0
    for base_id, s in STATS.items():
        reattack_id = f"{base_id}_cover_reattack"
        
        # Find cell
        cell = root.find(f".//mxCell[@id='{reattack_id}']")
        if cell is not None:
            # Update value
            txt = f"Ponowny Atak\n(Pt: {s['Pt']}%, Play: {s['Play']}%\nErr/Blk: {s['ErrBlk']}%)"
            cell.set('value', txt)
            count += 1
        else:
            print(f"Warning: Node {reattack_id} not found.")

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print(f"Updated {count} Re-Attack nodes with specific stats.")

if __name__ == "__main__":
    update_reattack_specifics()
