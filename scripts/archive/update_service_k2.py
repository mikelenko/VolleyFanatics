import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

# Data
# Service
SERVICE_STATS = {'Error': 18.6, 'Ace': 5.7, 'InPlay': 75.7}

# K2 Block
# We have 4 K2 Block nodes? No, diagram might have separate branches?
# Let's check IDs or just update all nodes with 'Zablokowany' in K2 area.
# From View File v3: 
# k2_blk_0 (ID around line 389), k2_blk_1, k2_blk_2, k2_blk_3.
# These are the "Zablokowany (X%)" yellow boxes.
K2_BLOCK_IDS = ['k2_blk_0', 'k2_blk_1', 'k2_blk_2', 'k2_blk_3']
K2_BLOCK_STATS = {'Kill': 13.8, 'Err': 30.7, 'Cont': 55.6}

# Slash
# Slash Edge/Node?
# Node "Przyjęcie piłka wraca" (new_slash_node_1).
# Edges: Attack -> Point/Def.
# Currently Slash leads to "Atak z kontry (A)" (k2_attack_0?? No, let's check).
# Actually, the previous diagram addition for Slash might have linked to standard K2 attack nodes?
# Or just "Atak z kontry (A)" which is general.
# If Slash leads to a GENERAL K2 attack node, updating that node affects all K2 attacks.
# We probably need a SPECIFIC Slash Attack path if we want specific 54% kill rate.
# But for now, user asked to "add blocks like earlier" for K2 block.
# And "expand freeball/slash".
# Let's update Service and K2 Blocks first as they are clear.
# For Slash, we will update the labels if explicit nodes exist, otherwise leave as generic K2 for now to avoid breaking structure unless we create new nodes.
# Let's check if Slash has its own Attack node.
# The `add_slash_node` script (if run or user did it) created `new_slash_node_1`.
# Let's see where it goes.
# It seems there is "Atak z kontry (A)"...
# Let's just do Service and K2 Block expansion first.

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
    geom.set("width", "70")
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
    
    # 1. SERVICE UPDATE
    # Find "Serwis drużyna A" (gj0A_QdQSku279NMe0tG-1)
    serve_node = root.find(".//*[@id='gj0A_QdQSku279NMe0tG-1']")
    if serve_node is not None:
        geom = serve_node.find("mxGeometry")
        x = int(float(geom.get('x')))
        y = int(float(geom.get('y')))
        
        # Add Error Node (Left)
        err_id = "serve_error"
        err_val = f"Błąd Serwisu\n({SERVICE_STATS['Error']}%)"
        err_node = create_node(err_id, err_val, x - 150, y, "rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
        graph_root.append(err_node)
        
        # Edge Serve -> Error
        edge_err = create_edge("edge_serve_err", "gj0A_QdQSku279NMe0tG-1", err_id, "", "#990000", dashed=True)
        graph_root.append(edge_err)
        
        # Add Ace Node (Right)
        ace_id = "serve_ace"
        ace_val = f"As Serwisowy\n({SERVICE_STATS['Ace']}%)"
        ace_node = create_node(ace_id, ace_val, x + 150, y, "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
        graph_root.append(ace_node)
        
        # Edge Serve -> Ace
        edge_ace = create_edge("edge_serve_ace", "gj0A_QdQSku279NMe0tG-1", ace_id, "", "#006600")
        graph_root.append(edge_ace)

    # 2. K2 BLOCK EXPANSION
    # Iterate over K2 Block IDs
    for blk_id in K2_BLOCK_IDS:
        cell = root.find(f".//mxCell[@id='{blk_id}']")
        if cell is not None:
            # Change main node to "Blok B"
            cell.set('value', 'Blok drużyna B')
            cell.set('style', "rounded=0;whiteSpace=wrap;html=1;") # Neutral color usually? Or keep yellow?
            # User said "add blocks like earlier" which implies keeping the structure and adding sub-nodes.
            
            geom = cell.find("mxGeometry")
            x = int(float(geom.get('x')))
            y = int(float(geom.get('y')))
            
            # Sub-node 1: Kill Block
            k_id = f"{blk_id}_kill"
            k_val = f"Punkt Blokiem\n({K2_BLOCK_STATS['Kill']}%)"
            k_node = create_node(k_id, k_val, x - 40, y + 80, "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;")
            graph_root.append(k_node)
            
            ek = create_edge(f"{blk_id}_ek", blk_id, k_id, "", "#006600")
            graph_root.append(ek)
            
            # Sub-node 2: Block Error (Tool)
            e_id = f"{blk_id}_err"
            e_val = f"Błąd Bloku\n({K2_BLOCK_STATS['Err']}%)"
            e_node = create_node(e_id, e_val, x + 40, y + 80, "rounded=0;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
            graph_root.append(e_node)
            
            ee = create_edge(f"{blk_id}_ee", blk_id, e_id, "", "#990000", dashed=True)
            graph_root.append(ee)
            
            # Sub-node 3: Continue (Wyblok) -> Defense?
            # Currently "Zablokowany" nodes are terminal in the current K2 draft?
            # Or do they lead somewhere?
            # Let's add a "Wyblok/Gramy" node?
            # Or just leave it as implied by the blocked node?
            # User asked for "bloczki jak wczesniej".
            # The earlier K1 block nodes had an edge to "Obrona".
            # Since K2 is the end of the diagram currently (no K3), we can just add a terminal "Wyblok" node.
            c_id = f"{blk_id}_cont"
            c_val = f"Wyblok\n({K2_BLOCK_STATS['Cont']}%)"
            c_node = create_node(c_id, c_val, x, y + 150, "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;")
            graph_root.append(c_node)
            
            ec = create_edge(f"{blk_id}_ec", blk_id, c_id, "", "#d6b656")
            graph_root.append(ec)

    tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
    print("Updated XML with Service and K2 Blocks.")

if __name__ == "__main__":
    main()
