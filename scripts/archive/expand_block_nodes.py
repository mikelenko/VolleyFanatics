import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Block IDs and Stats
NODES = [
    # Negative
    {'id': 'LMD6Mt_dlLRh9QUsBowc-2', 'Kill': 14.5, 'Err': 29.7, 'Cont': 55.8, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-41'}, 
    # 3M
    {'id': 'LMD6Mt_dlLRh9QUsBowc-15', 'Kill': 15.3, 'Err': 35.0, 'Cont': 49.6, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-42'},
    # Positive
    {'id': 'LMD6Mt_dlLRh9QUsBowc-18', 'Kill': 14.5, 'Err': 35.8, 'Cont': 49.8, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-43'},
    # Perfect
    {'id': 'LMD6Mt_dlLRh9QUsBowc-20', 'Kill': 14.7, 'Err': 34.6, 'Cont': 50.8, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-44'},
]

def create_node(id, val, x, y, style):
    node = ET.Element("mxCell")
    node.set("id", id)
    node.set("value", val)
    node.set("style", style)
    node.set("vertex", "1")
    node.set("parent", "1")
    
    geom = ET.SubElement(node, "mxGeometry")
    geom.set("x", str(x))
    geom.set("y", str(y))
    geom.set("width", "80")
    geom.set("height", "60")
    geom.set("as", "geometry")
    return node

def create_edge(id, src, tgt, val, color, dashed=False):
    style = f"endArrow=classic;html=1;rounded=0;strokeColor={color};"
    if dashed:
        style += "dashed=1;"
        
    edge = ET.Element("mxCell")
    edge.set("id", id)
    edge.set("value", val)
    edge.set("style", style)
    edge.set("edge", "1")
    edge.set("parent", "1")
    edge.set("source", src)
    edge.set("target", tgt)
    
    geom = ET.SubElement(edge, "mxGeometry")
    geom.set("relative", "1")
    geom.set("as", "geometry")
    return edge

def main():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    graph_root = root.find(".//root")
    
    for i, data in enumerate(NODES):
        node_id = data['id']
        cell = root.find(f".//mxCell[@id='{node_id}']")
        
        if cell is not None:
            # 1. Reset main node label
            cell.set('value', 'Blok drużyna A')
            
            # Get geometry for positioning new nodes
            geom = cell.find("mxGeometry")
            x = int(float(geom.get('x')))
            y = int(float(geom.get('y')))
            
            # 2. Create Kill Block Node (Point A)
            kill_id = f"{node_id}_kill"
            kill_val = f"Punkt Blokiem\n({data['Kill']}%)"
            kill_node = create_node(kill_id, kill_val, x - 50, y + 100, "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
            graph_root.append(kill_node)
            
            # Edge: Block -> Kill
            edge_kill = create_edge(f"{node_id}_edge_kill", node_id, kill_id, "", "#006600")
            graph_root.append(edge_kill)
            
            # 3. Create Block Error Node (Point B)
            err_id = f"{node_id}_err"
            err_val = f"Błąd Bloku\n({data['Err']}%)"
            err_node = create_node(err_id, err_val, x + 50, y + 100, "rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
            graph_root.append(err_node)
            
            # Edge: Block -> Error
            edge_err = create_edge(f"{node_id}_edge_err", node_id, err_id, "", "#990000", dashed=True)
            graph_root.append(edge_err)
            
            # 4. Update Existing Defense Edge (Rebound/Continue)
            # Find edge from node_id to DefTarget
            def_target = data['DefTarget'] # Or check existing edges
            
            # Search for outgoing edges from this node
            # Edges are often defined separately, source=node_id
            for edge in root.findall(f".//mxCell[@source='{node_id}']"):
                tgt = edge.get('target')
                # Assume the edge to Defense is the one pointing to our known defense target
                # OR just any edge that isn't the ones we just added (though we just added them, they are at end of list)
                
                # Check if target is Defense
                # Just identify by ID or style? 
                # Let's target the specific Defense Node we know from the diagram structure
                if tgt == def_target:
                    # Update label
                    edge.set('value', f"Wyblok\n({data['Cont']}%)")
                    print(f"Updated Defense Edge for {node_id}")

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("Expanded Block Nodes.")

if __name__ == "__main__":
    main()
