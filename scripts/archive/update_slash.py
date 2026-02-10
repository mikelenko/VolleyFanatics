import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Slash Stats
SLASH_STATS = {'Point': 54.4, 'Error': 3.9, 'Blocked': 2.2, 'InPlay': 39.4}

def update_slash():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    graph_root = root.find(".//root")
    
    # Identify Slash start node: "Przyjęcie piłka wraca"
    # Find node with this value
    slash_node = None
    for cell in root.findall(".//mxCell"):
        val = cell.get('value', '')
        if 'piłka wraca' in val.lower():
            slash_node = cell
            break
            
    if slash_node:
        nid = slash_node.get('id')
        geom = slash_node.find("mxGeometry")
        x = int(float(geom.get('x')))
        y = int(float(geom.get('y')))
        
        # We need to expand this into outcomes or just label the outgoing edge?
        # User said "rozwinac co sie dzieje po freeball i pila wraca" (expand what happens after...).
        # So we should add Outcome Nodes.
        
        # 1. Point (Kill Slash)
        p_id = "slash_point"
        p_val = f"Punkt (Slash)\n({SLASH_STATS['Point']}%)"
        # Position: Left
        p_node = ET.Element("mxCell")
        p_node.set("id", p_id)
        p_node.set("value", p_val)
        p_node.set("style", "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
        p_node.set("vertex", "1")
        p_node.set("parent", "1")
        g = ET.SubElement(p_node, "mxGeometry")
        g.set("x", str(x - 100))
        g.set("y", str(y + 100))
        g.set("width", "80")
        g.set("height", "60")
        g.set("as", "geometry")
        graph_root.append(p_node)
        
        # Edge Slash -> Point
        ep = ET.Element("mxCell")
        ep.set("id", "edge_slash_point")
        ep.set("style", "endArrow=classic;html=1;rounded=0;strokeColor=#006600;")
        ep.set("edge", "1")
        ep.set("parent", "1")
        ep.set("source", nid)
        ep.set("target", p_id)
        ge = ET.SubElement(ep, "mxGeometry")
        ge.set("relative", "1")
        ge.set("as", "geometry")
        graph_root.append(ep)
        
        # 2. Error
        e_id = "slash_error"
        e_val = f"Błąd (Slash)\n({SLASH_STATS['Error']}%)"
        e_node = ET.Element("mxCell")
        e_node.set("id", e_id)
        e_node.set("value", e_val)
        e_node.set("style", "rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
        e_node.set("vertex", "1")
        e_node.set("parent", "1")
        g = ET.SubElement(e_node, "mxGeometry")
        g.set("x", str(x - 20))
        g.set("y", str(y + 100))
        g.set("width", "80")
        g.set("height", "60")
        g.set("as", "geometry")
        graph_root.append(e_node)
        
        ee = ET.Element("mxCell")
        ee.set("id", "edge_slash_error")
        ee.set("style", "endArrow=classic;html=1;rounded=0;strokeColor=#990000;dashed=1;")
        ee.set("edge", "1")
        ee.set("parent", "1")
        ee.set("source", nid)
        ee.set("target", e_id)
        ge = ET.SubElement(ee, "mxGeometry")
        ge.set("relative", "1")
        ge.set("as", "geometry")
        graph_root.append(ee)
        
        # 3. Blocked?
        # Usually leads to cover/rebound. Let's group with InPlay?
        # Or add small node. 2.2% is small.
        # Let's Skip Block/Error separation if small?
        # User likes boxes.
        
        # 4. InPlay (Transition)
        # Leads to Opponent Counter? (i.e. we failed to kill the slash).
        # "Gra dalej"
        c_id = "slash_cont"
        c_val = f"Gra dalej\n({SLASH_STATS['InPlay'] + SLASH_STATS['Blocked']}%)"
        c_node = ET.Element("mxCell")
        c_node.set("id", c_id)
        c_node.set("value", c_val)
        c_node.set("style", "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;")
        c_node.set("vertex", "1")
        c_node.set("parent", "1")
        g = ET.SubElement(c_node, "mxGeometry")
        g.set("x", str(x + 60))
        g.set("y", str(y + 100))
        g.set("width", "80")
        g.set("height", "60")
        g.set("as", "geometry")
        graph_root.append(c_node)
        
        ec = ET.Element("mxCell")
        ec.set("id", "edge_slash_cont")
        ec.set("style", "endArrow=classic;html=1;rounded=0;strokeColor=#d6b656;")
        ec.set("edge", "1")
        ec.set("parent", "1")
        ec.set("source", nid)
        ec.set("target", c_id)
        ge = ET.SubElement(ec, "mxGeometry")
        ge.set("relative", "1")
        ge.set("as", "geometry")
        graph_root.append(ec)
        
        tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
        print("Updated Slash nodes.")
    else:
        print("Slash node not found.")

if __name__ == "__main__":
    update_slash()
