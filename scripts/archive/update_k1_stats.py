import xml.etree.ElementTree as ET
import re

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml' # Overwrite

STATS = {
    'NEGATIVE': {'Blocked': 9.3, 'Error': 8.1},
    '3M':       {'Blocked': 8.5, 'Error': 5.8},
    'POSITIVE': {'Blocked': 6.5, 'Error': 4.7},
    'PERFECT':  {'Blocked': 6.5, 'Error': 4.5}
}

# Mapping: ReceptionType -> { 'Blocked': ID, 'Error': ID }
NODE_MAP = {
    'NEGATIVE': {
        'Blocked': 'gj0A_QdQSku279NMe0tG-59',
        'Error':   'gj0A_QdQSku279NMe0tG-51'
    },
    '3M': {
        'Blocked': 'gj0A_QdQSku279NMe0tG-60',
        'Error':   'gj0A_QdQSku279NMe0tG-53'
    },
    'POSITIVE': {
        'Blocked': 'gj0A_QdQSku279NMe0tG-61',
        'Error':   'gj0A_QdQSku279NMe0tG-54'
    },
    'PERFECT': {
        'Blocked': 'gj0A_QdQSku279NMe0tG-62',
        'Error':   'gj0A_QdQSku279NMe0tG-57'
    }
}

def update_xml():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    for r_type, ids in NODE_MAP.items():
        stats = STATS[r_type]
        
        # Update Blocked Node
        blk_id = ids['Blocked']
        for cell in root.findall(f".//mxCell[@id='{blk_id}']"):
            val = cell.get('value')
            # Regex to replace existing percentage or append
            # Pattern: look for (...%) or just replace the whole value string carefully
            # Current values look like "Atak zablokowany po ...\n(6.6%)"
            
            # Simple approach: Split by newline, take first part, add new percentage
            if val:
                parts = val.split('\n')
                base_text = parts[0]
                new_val = f"{base_text}\n({stats['Blocked']}%)"
                cell.set('value', new_val)
                print(f"Updated {blk_id} ({r_type} Blocked) to {stats['Blocked']}%")
        
        # Update Error Node
        err_id = ids['Error']
        for cell in root.findall(f".//mxCell[@id='{err_id}']"):
            val = cell.get('value')
            if val:
                parts = val.split('\n')
                base_text = parts[0]
                new_val = f"{base_text}\n({stats['Error']}%)"
                cell.set('value', new_val)
                print(f"Updated {err_id} ({r_type} Error) to {stats['Error']}%")

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("XML Updated Successfully.")

if __name__ == "__main__":
    update_xml()
