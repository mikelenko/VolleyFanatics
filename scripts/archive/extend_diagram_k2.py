import xml.etree.ElementTree as ET
import copy

# Configuration
INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v1_stats.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2.drawio.xml'

# Layout Constants
Y_START = 930   # Y of Wystawa nodes
Y_ATTACK = 1050 # Y of Attack nodes
Y_OUTCOME = 1170 # Y of Outcome nodes
X_ERROR_BASE = 900 # X start for error nodes
X_BLOCK_BASE = 700 # X start for blocked nodes

# Stats (Calculated previously)
# Path Order: Negative (Col 1), 3M (Col 2), Positive (Col 3), Perfect (Col 4)
# Parent IDs from the XML analysis:
PARENTS = [
    {'id': 'LMD6Mt_dlLRh9QUsBowc-49', 'name': 'Neg', 'x': 41, 'stats': {'Point': 47.1, 'Error': 3.3, 'Blocked': 4.9, 'Defense': 44.7}},
    {'id': 'LMD6Mt_dlLRh9QUsBowc-51', 'name': '3M',  'x': 151, 'stats': {'Point': 59.2, 'Error': 2.7, 'Blocked': 3.8, 'Defense': 34.3}},
    {'id': 'LMD6Mt_dlLRh9QUsBowc-52', 'name': 'Pos', 'x': 261, 'stats': {'Point': 63.3, 'Error': 2.8, 'Blocked': 3.4, 'Defense': 30.4}},
    {'id': 'LMD6Mt_dlLRh9QUsBowc-53', 'name': 'Perf', 'x': 369, 'stats': {'Point': 65.1, 'Error': 2.4, 'Blocked': 2.7, 'Defense': 29.8}}
]

def create_node(id, value, x, y, width=70, height=60, style="rounded=0;whiteSpace=wrap;html=1;"):
    node = ET.Element("mxCell")
    node.set("id", id)
    node.set("value", value)
    node.set("style", style)
    node.set("vertex", "1")
    node.set("parent", "1")
    
    geom = ET.SubElement(node, "mxGeometry")
    geom.set("x", str(x))
    geom.set("y", str(y))
    geom.set("width", str(width))
    geom.set("height", str(height))
    geom.set("as", "geometry")
    return node

def create_edge(id, source, target, style="endArrow=classic;html=1;rounded=0;"):
    edge = ET.Element("mxCell")
    edge.set("id", id)
    edge.set("value", "")
    edge.set("style", style)
    edge.set("edge", "1")
    edge.set("parent", "1")
    edge.set("source", source)
    edge.set("target", target)
    
    geom = ET.SubElement(edge, "mxGeometry")
    geom.set("relative", "1")
    geom.set("as", "geometry")
    return edge

def main():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    # Find the root mxGraphModel/root
    graph_root = root.find(".//root")
    
    unique_counter = 1000 
    
    for i, p in enumerate(PARENTS):
        # 1. Create Attack Node
        attack_node_id = f"k2_attack_{i}"
        attack_val = f"Atak z kontry (A)\n(100%)" # Assuming 100% of sets lead to attacks for simplicity or flow
        attack_node = create_node(attack_node_id, attack_val, p['x'], Y_ATTACK)
        graph_root.append(attack_node)
        
        # Link Set -> Attack
        edge_id = f"edge_set_att_{i}"
        edge = create_edge(edge_id, p['id'], attack_node_id)
        graph_root.append(edge)
        
        # 2. Key Outcomes
        stats = p['stats']
        
        # A. Point (Green)
        # Position: Directly below
        pt_node_id = f"k2_point_{i}"
        pt_val = f"Punkt z kontry\n({stats['Point']}%)"
        pt_node = create_node(pt_node_id, pt_val, p['x'], Y_OUTCOME, style="rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
        graph_root.append(pt_node)
        
        # Link Attack -> Point
        graph_root.append(create_edge(f"edge_att_pt_{i}", attack_node_id, pt_node_id, style="endArrow=classic;html=1;rounded=0;strokeColor=#006600;"))
        
        # B. Defense (Yellow/Orange - Continue)
        # Position: Shifted right slightly, staggered? 
        # Since columns are tight, let's put Defense slightly offset down-right or separate column?
        # Let's put Defense vertically below Point? No flow continues.
        # Let's shift X slightly for Defense if possible, or put it between columns?
        # Actually, let's put Defense at Y_OUTCOME + 80? No.
        # Let's put Defense to the right of Point, but width is issue.
        # Let's use small nodes for outcomes?
        # Or Just place Defense at Y_OUTCOME but shifted X+80.
        # Be careful of overlapping next column (X+110). 
        # Shift X+60.
        # For last column (Perf, x=369), X+60 = 429. Space is free to right.
        # For others, X+60 overlaps next column.
        # Solution: Zig-Zag Y?
        # Set Y_OUTCOME_DEF = Y_OUTCOME + 70.
        # Placed below Point?
        # Flow: Atak -> Punkt (Straight)
        # Atak -> Obrona (Curved right)
        
        def_node_id = f"k2_def_{i}"
        def_val = f"Obrona (B)\n({stats['Defense']}%)"
        # Place below Point for vertical layout
        def_node = create_node(def_node_id, def_val, p['x'], Y_OUTCOME + 80, style="rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;")
        graph_root.append(def_node)
        
        # Link Attack -> Defense (pass through Point visually or curve around)
        # Curve: exitX=1, entryX=1?
        graph_root.append(create_edge(f"edge_att_def_{i}", attack_node_id, def_node_id, style="endArrow=classic;html=1;rounded=0;entryX=0.5;entryY=0;exitX=1;exitY=0.5;edgeStyle=orthogonalEdgeStyle;"))
        
        # C. Error (Red) - Grouped to right?
        # Reuse X_ERROR_BASE + i*80
        err_x = X_ERROR_BASE + (i * 80)
        err_node_id = f"k2_err_{i}"
        err_val = f"Błąd Atak\n({stats['Error']}%)"
        err_node = create_node(err_node_id, err_val, err_x, Y_ATTACK + 40, style="rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
        graph_root.append(err_node)
        
        graph_root.append(create_edge(f"edge_att_err_{i}", attack_node_id, err_node_id, style="endArrow=classic;html=1;rounded=0;strokeColor=#990000;dashed=1;"))

        # D. Blocked (Red/Orange)
        # Reuse X_BLOCK_BASE + i*80
        blk_x = X_BLOCK_BASE + (i * 80)
        blk_node_id = f"k2_blk_{i}"
        blk_val = f"Zablokowany\n({stats['Blocked']}%)"
        blk_node = create_node(blk_node_id, blk_val, blk_x, Y_ATTACK + 40, style="rounded=0;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;")
        graph_root.append(blk_node)
        
        graph_root.append(create_edge(f"edge_att_blk_{i}", attack_node_id, blk_node_id, style="endArrow=classic;html=1;rounded=0;strokeColor=#d79b00;dashed=1;"))

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print(f"Generated {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
