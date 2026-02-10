import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v2_styled.drawio.xml'

# Stats
K1_STATS = {
    'NEGATIVE': {'ID': 'gj0A_QdQSku279NMe0tG-38', 'Point': 36.8, 'Defense': 45.8, 'Def_Target': 'LMD6Mt_dlLRh9QUsBowc-2'},
    '3M':       {'ID': 'gj0A_QdQSku279NMe0tG-43', 'Point': 52.6, 'Defense': 33.1, 'Def_Target': 'LMD6Mt_dlLRh9QUsBowc-15'},
    'POSITIVE': {'ID': 'gj0A_QdQSku279NMe0tG-44', 'Point': 61.2, 'Defense': 27.6, 'Def_Target': 'LMD6Mt_dlLRh9QUsBowc-18'},
    'PERFECT':  {'ID': 'gj0A_QdQSku279NMe0tG-45', 'Point': 63.5, 'Defense': 25.5, 'Def_Target': 'LMD6Mt_dlLRh9QUsBowc-20'}
}

Y_POINT = 700 # Below Attack (585)

def create_point_node(id, val, x, y):
    node = ET.Element("mxCell")
    node.set("id", id)
    node.set("value", val)
    node.set("style", "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
    node.set("vertex", "1")
    node.set("parent", "1")
    
    geom = ET.SubElement(node, "mxGeometry")
    geom.set("x", str(x))
    geom.set("y", str(y))
    geom.set("width", "70")
    geom.set("height", "60")
    geom.set("as", "geometry")
    return node

def create_edge(id, src, tgt, color):
    edge = ET.Element("mxCell")
    edge.set("id", id)
    edge.set("value", "")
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
    
    for key, data in K1_STATS.items():
        src_id = data['ID']
        
        # 1. FIND X COORDINATE of Source Node
        src_node = root.find(f".//mxCell[@id='{src_id}']/mxGeometry")
        src_x = int(float(src_node.get('x'))) if src_node is not None else 0
        
        # 2. CREATE POINT NODE
        pt_id = f"k1_point_{key.lower()}"
        pt_val = f"Punkt dla B\n({data['Point']}%)"
        pt_node = create_point_node(pt_id, pt_val, src_x, Y_POINT)
        graph_root.append(pt_node)
        
        # 3. CREATE EDGE TO POINT
        pt_edge = create_edge(f"edge_k1_pt_{key.lower()}", src_id, pt_id, "#006600")
        graph_root.append(pt_edge)
        
        # 4. UPDATE DEFENSE EDGE LABEL
        # Find existing edge to Def_Target
        def_target = data['Def_Target']
        edge = None
        for e in root.findall(f".//mxCell[@source='{src_id}'][@target='{def_target}']"):
            edge = e
            break
        
        if edge is not None:
            # Set label
            edge.set('value', f"Obrona\n({data['Defense']}%)")
            # Set style to Yellow/Defense color
            current_style = edge.get('style')
            # remove strokeColor if exists
            # append new strokeColor #d6b656
            edge.set('style', "endArrow=classic;html=1;rounded=0;strokeColor=#d6b656;")
            print(f"Updated Defense Edge for {key}")
        else:
            print(f"WARNING: Defense edge not found for {key} -> {def_target}")

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("Updated K1 Outcomes.")

if __name__ == "__main__":
    main()
