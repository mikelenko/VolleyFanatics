import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Stats from analysis
BLOCK_STATS = {
    'NEGATIVE': {'ID': 'LMD6Mt_dlLRh9QUsBowc-2',  'Point': 14.5, 'Error': 29.7, 'Continue': 55.8},
    '3M':       {'ID': 'LMD6Mt_dlLRh9QUsBowc-15', 'Point': 15.3, 'Error': 35.0, 'Continue': 49.6},
    'POSITIVE': {'ID': 'LMD6Mt_dlLRh9QUsBowc-18', 'Point': 14.5, 'Error': 35.8, 'Continue': 49.8},
    'PERFECT':  {'ID': 'LMD6Mt_dlLRh9QUsBowc-20', 'Point': 14.7, 'Error': 34.6, 'Continue': 50.8}
}

def update_block_nodes():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    for key, data in BLOCK_STATS.items():
        node_id = data['ID']
        # Find cell
        cell = root.find(f".//mxCell[@id='{node_id}']")
        if cell is not None:
            # Construct new label
            # Keep "Blok drużyna A"
            # Add breakdown
            # Use &#xa; for newline in XML attribute if setting directly, but ET handles \n usually?
            # Draw.io uses HTML labels often or simple text with newlines.
            
            # Formatting: 
            # Blok drużyna A
            # (Kill: 14.5%, Err: 29.7%, Cont: 55.8%)
            
            new_val = f"Blok drużyna A\n(Kill: {data['Point']}%, Err: {data['Error']}%, Tou: {data['Continue']}%)"
            cell.set('value', new_val)
            
            # Maybe make it wider? 90 might be too small for this text.
            geom = cell.find("mxGeometry")
            if geom is not None:
                # Increase width from 90 to 120 for readability
                geom.set('width', '160')
                geom.set('height', '50')
                
            print(f"Updated Block Node {node_id} for {key}")
        else:
            print(f"Node {node_id} not found!")

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("Updated Block nodes successfully.")

if __name__ == "__main__":
    update_block_nodes()
