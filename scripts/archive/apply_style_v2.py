import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml'

# Styles
STYLE_POINT = "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;"
STYLE_ERROR = "rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;"
STYLE_BLOCKED = "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;"
STYLE_DEFENSE = "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;"
STYLE_DEFAULT = "rounded=0;whiteSpace=wrap;html=1;"

EDGE_POINT = "endArrow=classic;html=1;rounded=0;strokeColor=#006600;"
EDGE_ERROR = "endArrow=classic;html=1;rounded=0;strokeColor=#990000;dashed=1;"
EDGE_BLOCKED = "endArrow=classic;html=1;rounded=0;strokeColor=#d79b00;dashed=1;"
EDGE_DEFENSE = "endArrow=classic;html=1;rounded=0;strokeColor=#d6b656;"

def get_node_type(val):
    val_lower = val.lower() if val else ""
    if "punkt" in val_lower or "koniec akcji" in val_lower:
        return "POINT"
    if "błąd" in val_lower or "error" in val_lower:
        return "ERROR"
    if "zablokowany" in val_lower:
        return "BLOCKED"
    if "obrona" in val_lower or "freeball" in val_lower or "piłka wraca" in val_lower:
        return "DEFENSE"
    return "OTHER"

def main():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    # Map for edge styling updates (Target ID -> Style)
    node_styles = {}

    # 1. Update Vertices
    for cell in root.findall(".//mxCell"):
        cid = cell.get("id")
        val = cell.get("value")
        vertex = cell.get("vertex")
        
        if vertex == "1" and val:
            ntype = get_node_type(val)
            if ntype == "POINT":
                cell.set("style", STYLE_POINT)
                node_styles[cid] = "POINT"
            elif ntype == "ERROR":
                cell.set("style", STYLE_ERROR)
                node_styles[cid] = "ERROR"
            elif ntype == "BLOCKED":
                cell.set("style", STYLE_BLOCKED)
                node_styles[cid] = "BLOCKED"
            elif ntype == "DEFENSE":
                cell.set("style", STYLE_DEFENSE)
                node_styles[cid] = "DEFENSE"
            else:
                # Ensure actions are consistent (clean boxes)
                current_style = cell.get("style", "")
                if "rounded" not in current_style: # Apply default if not present or inconsistent
                     cell.set("style", STYLE_DEFAULT)
    
    # 2. Update Edges based on Target Node Type
    for cell in root.findall(".//mxCell"):
        edge = cell.get("edge")
        target_id = cell.get("target")
        
        if edge == "1" and target_id in node_styles:
            t_type = node_styles[target_id]
            if t_type == "POINT":
                cell.set("style", EDGE_POINT)
            elif t_type == "ERROR":
                cell.set("style", EDGE_ERROR)
            elif t_type == "BLOCKED":
                cell.set("style", EDGE_BLOCKED)
            # Optional: Style edges to defense? Maybe keep standard flow for defense as it is continuation.
            # But K2 had standard edges for continuation. 
            # In V1, Defense edges were just lines. 
            # Let's keep Defense edges standard black to indicate "flow continues", 
            # unlike Error/Point which is "stops", and Blocked which is specific.
            # However, looking at my K2 script, I didn't style defense edges specifically.
            pass

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print(f"Generated {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
