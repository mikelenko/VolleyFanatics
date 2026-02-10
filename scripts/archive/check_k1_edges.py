import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml'

# Attack Nodes
ATTACK_IDS = {
    'NEGATIVE': 'gj0A_QdQSku279NMe0tG-38',
    '3M':       'gj0A_QdQSku279NMe0tG-43',
    'POSITIVE': 'gj0A_QdQSku279NMe0tG-44',
    'PERFECT':  'gj0A_QdQSku279NMe0tG-45'
}

def check_edges():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    for r_type, src_id in ATTACK_IDS.items():
        print(f"--- Edges from {r_type} Attack ({src_id}) ---")
        edges = root.findall(f".//mxCell[@source='{src_id}'][@edge='1']")
        found_point = False
        for e in edges:
            tid = e.get('target')
            # Get target value
            target_node = root.find(f".//mxCell[@id='{tid}']")
            t_val = target_node.get('value') if target_node is not None else "Unknown"
            print(f" -> Target: {tid} | {t_val.replace(chr(10), ' ')}")
            
            if "koniec akcji" in t_val.lower() and ("drużyna b" in t_val.lower() or "b" in t_val.lower()):
                found_point = True

        if not found_point:
            print(f"WARNING: No edge to 'Point/End of Action' found for {r_type} Attack!")

if __name__ == "__main__":
    check_edges()
