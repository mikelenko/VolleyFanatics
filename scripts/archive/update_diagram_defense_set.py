import xml.etree.ElementTree as ET

# Stats calculated previously
stats = {
    'NEGATIVE': 69.5,
    '3M': 59.4,
    'POSITIVE': 52.3,
    'PERFECT': 47.8
}

# Mapping: Reception Type -> Wystawa Node ID
# Verified path: Attack -> Block -> Obrona -> Wystawa
id_map = {
    'NEGATIVE': 'LMD6Mt_dlLRh9QUsBowc-49',
    '3M':       'LMD6Mt_dlLRh9QUsBowc-51',
    'POSITIVE': 'LMD6Mt_dlLRh9QUsBowc-52',
    'PERFECT':  'LMD6Mt_dlLRh9QUsBowc-53'
}

source_file = "Przepływ zagrań v1_stats.drawio.xml"
# Overwrite same file or create new? Let's overwrite to keep it simple for user.
target_file = "Przepływ zagrań v1_stats.drawio.xml"

tree = ET.parse(source_file)
root = tree.getroot()

def find_cell_by_id(node_id):
    for cell in root.iter('mxCell'):
        if cell.get('id') == node_id:
            return cell
    return None

print("Updating Wystawa nodes...")

for qual, node_id in id_map.items():
    cell = find_cell_by_id(node_id)
    if cell is not None:
        val = cell.get('value', '')
        pct = stats[qual]
        # Append percentage if not already present (simple check)
        if '(69.' in val or '(59.' in val or '(52.' in val or '(47.' in val:
            print(f"Skipping {node_id} (already updated?)")
            continue
            
        new_val = f"{val}\n({pct:.1f}%)"
        cell.set('value', new_val)
        print(f"Updated {node_id} ({qual}) -> {pct:.1f}%")
    else:
        print(f"Node {node_id} not found!")

tree.write(target_file, encoding='UTF-8', xml_declaration=True)
print(f"Saved {target_file}")
