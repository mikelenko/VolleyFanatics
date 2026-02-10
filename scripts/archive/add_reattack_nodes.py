import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Stats
# Point: 16.4%, Error: 6.1%, Blocked: 10.1%, InPlay: 67.3%
# Combined Err/Blk = 16.2%
STATS_TEXT = "Pt: 16.4%, Play: 67.3%\nErr/Blk: 16.2%"

def add_reattack_nodes():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    graph_root = root.find(".//root")
    
    # Find Asekuracja nodes
    # They were named {parent_id}_cover in add_cover_nodes.py
    # We can search for cells with value containing "Asekuracja"
    
    count = 0
    for cell in root.findall(".//mxCell"):
        val = cell.get('value', '')
        if 'Asekuracja' in val:
            nid = cell.get('id')
            geom = cell.find("mxGeometry")
            if geom is not None:
                x = int(float(geom.get('x')))
                y = int(float(geom.get('y')))
                
                # Creates "Ponowny Atak" node below Asekuracja
                # Or to the right? Asekuracja was added at x+120 relative to Block.
                # Let's add Re-Attack below Asekuracja.
                
                ra_id = f"{nid}_reattack"
                ra_val = f"Ponowny Atak\n({STATS_TEXT})"
                
                ra_node = ET.Element("mxCell")
                ra_node.set("id", ra_id)
                ra_node.set("value", ra_val)
                # White/Neutral color
                ra_node.set("style", "rounded=0;whiteSpace=wrap;html=1;") 
                ra_node.set("vertex", "1")
                ra_node.set("parent", "1")
                
                g = ET.SubElement(ra_node, "mxGeometry")
                g.set("x", str(x))
                g.set("y", str(y + 80)) # Below
                g.set("width", "110") # Slightly wider for text
                g.set("height", "60")
                g.set("as", "geometry")
                
                graph_root.append(ra_node)
                
                # Edge
                edge = ET.Element("mxCell")
                edge.set("id", f"{nid}_edge_ra")
                edge.set("value", "")
                edge.set("style", "endArrow=classic;html=1;rounded=0;")
                edge.set("edge", "1")
                edge.set("parent", "1")
                edge.set("source", nid)
                edge.set("target", ra_id)
                
                ge = ET.SubElement(edge, "mxGeometry")
                ge.set("relative", "1")
                ge.set("as", "geometry")
                
                graph_root.append(edge)
                count += 1
                
    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print(f"Added {count} Re-Attack nodes.")

if __name__ == "__main__":
    add_reattack_nodes()
