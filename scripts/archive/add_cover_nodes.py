import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Stats (Def = Opponent Dig, Cov = Self Cover)
STATS = [
    # Negative
    {'id': 'LMD6Mt_dlLRh9QUsBowc-2', 'Def': 44.0, 'Cov': 11.6, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-41'}, 
    # 3M
    {'id': 'LMD6Mt_dlLRh9QUsBowc-15', 'Def': 42.0, 'Cov': 7.2, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-42'},
    # Positive
    {'id': 'LMD6Mt_dlLRh9QUsBowc-18', 'Def': 41.6, 'Cov': 5.5, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-43'},
    # Perfect
    {'id': 'LMD6Mt_dlLRh9QUsBowc-20', 'Def': 37.9, 'Cov': 5.1, 'DefTarget': 'LMD6Mt_dlLRh9QUsBowc-44'},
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

def create_edge(id, src, tgt, val, color):
    edge = ET.Element("mxCell")
    edge.set("id", id)
    edge.set("value", val)
    edge.set("style", f"endArrow=classic;html=1;rounded=0;strokeColor={color};")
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
    
    for i, data in enumerate(STATS):
        node_id = data['id']
        cell = root.find(f".//mxCell[@id='{node_id}']")
        
        if cell is not None:
            geom = cell.find("mxGeometry")
            x = int(float(geom.get('x')))
            y = int(float(geom.get('y')))
            
            # 1. Update Existing Defense Edge
            # Find edge to DefTarget
            def_target = data['DefTarget']
            found_def_edge = False
            for edge in root.findall(f".//mxCell[@source='{node_id}']"):
                if edge.get('target') == def_target:
                    edge.set('value', f"Do Obrony\n({data['Def']}%)")
                    found_def_edge = True
            
            if not found_def_edge:
                print(f"Warning: Defense edge for {node_id} not found.")

            # 2. Add Cover Node
            cov_id = f"{node_id}_cover"
            cov_val = f"Asekuracja\n({data['Cov']}%)"
            # Place it to the right of Block? or Left?
            # Defense is usually down.
            # Block Error/Kill are below.
            # Let's put Cover to the side.
            cov_node = create_node(cov_id, cov_val, x + 120, y + 20, "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;")
            graph_root.append(cov_node)
            
            # 3. Add Edge to Cover
            ec = create_edge(f"{node_id}_edge_cov", node_id, cov_id, "Nabicie", "#d6b656")
            graph_root.append(ec)
            
    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("Updated Cover nodes.")

if __name__ == "__main__":
    main()
