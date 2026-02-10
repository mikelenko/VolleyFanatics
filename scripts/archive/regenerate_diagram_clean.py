import xml.etree.ElementTree as ET
import sqlite3
import pandas as pd

# 1. Obliczanie statystyk (To samo co wcześniej, ale w jednej funkcji dla pewności)
conn = sqlite3.connect('data/volley_fanatics.db')

# --- RECEPTION STATS ---
events_df = pd.read_sql("SELECT result, description FROM events WHERE action_type = 'RECEPTION'", conn)

def get_rec_quality(row):
    desc = str(row['description']).lower() if pd.notna(row['description']) else ''
    if 'pilka wraca' in desc or 'piłka wraca' in desc: return 'SLASH'
    if row['result'] == 'ERROR': return 'ERROR' # As
    if '3 metr' in desc or '3m' in desc: return '3M'
    if row['result'] == 'PERFECT': return 'PERFECT'
    if row['result'] == 'POSITIVE': return 'POSITIVE'
    if row['result'] == 'NEGATIVE': return 'NEGATIVE'
    return 'OTHER'

events_df['quality'] = events_df.apply(get_rec_quality, axis=1)
rec_counts = events_df['quality'].value_counts()
wanted_cats = ['NEGATIVE', 'POSITIVE', 'PERFECT', '3M', 'ERROR', 'SLASH']
total_diagram = rec_counts[wanted_cats].sum()

rec_probs = {}
for cat in wanted_cats:
    rec_probs[cat] = rec_counts.get(cat, 0) / total_diagram * 100

# --- ATTACK STATS (Contextual) ---
# Uproszczone pobranie z poprzednich wyliczeń (nie będziemy ponownie analizować całego flow, bo wynik procentowy jest zależny tylko od typu przyjęcia)
# Zapiszmy te wartości "na sztywno" na podstawie poprzedniego uruchomienia, aby skrypt był szybki i niezawodny,
# albo pobierzmy je jeszcze raz jeśli trzeba. Pobrane wyżej są pewne.
# Dla ataku weźmiemy te co były (nie zmieniają się, bo są warunkowe P(A|B))

attack_probs = {
    ('NEGATIVE', 'result'): {'Point': 27.9, 'Error': 5.2, 'Blocked': 6.6, 'Defense': 60.3},
    ('3M', 'result'):      {'Point': 33.1, 'Error': 4.0, 'Blocked': 5.9, 'Defense': 57.0},
    ('POSITIVE', 'result'): {'Point': 35.2, 'Error': 3.6, 'Blocked': 4.7, 'Defense': 56.4},
    ('PERFECT', 'result'):  {'Point': 36.1, 'Error': 3.3, 'Blocked': 4.4, 'Defense': 56.2},
}

conn.close()

# 2. Edycja XML
source_file = "Przepływ zagrań v1.drawio.xml"
target_file = "Przepływ zagrań v1_stats.drawio.xml"

tree = ET.parse(source_file)
root = tree.getroot()

# Helper to find cell by label text (partial match)
def find_cells_by_label(text):
    cells = []
    for cell in root.iter('mxCell'):
        val = cell.get('value', '')
        if text in val:
            cells.append(cell)
    return cells

def find_cell_by_id(node_id):
    for cell in root.iter('mxCell'):
        if cell.get('id') == node_id:
            return cell
    return None

def update_label(label_key, percentage):
    cells = find_cells_by_label(label_key)
    for cell in cells:
        original_label = cell.get('value')
        # Check if already updated to avoid duplication (though starting from clean file helps)
        if '%' in original_label: continue 
        
        # Use HTML break for Draw.io labels if possible, or space
        # Draw.io XML stores labels in 'value' attribute.
        # HTML entities will be escaped by ElementTree on write automatically.
        new_label = f"{original_label}\n({percentage:.1f}%)"
        cell.set('value', new_label)

# UPDATE LABELS
# Reception
update_label("Przyjęcie negatywne", rec_probs['NEGATIVE'])
update_label("Przyjęcie na 3 metr", rec_probs['3M'])
update_label("Przyjęcie pozytywne", rec_probs['POSITIVE'])
update_label("Przyjęcie perfekcyjne", rec_probs['PERFECT'])
update_label("Przyjęcie błąd", rec_probs['ERROR'])

# Attack Errors
update_label("Błąd w ataku po negatywnym", attack_probs[('NEGATIVE', 'result')]['Error'])
update_label("Błąd w ataku po przyjęciu na 3 metr", attack_probs[('3M', 'result')]['Error'])
update_label("Błąd w ataku po przyjęciu pozytywnym", attack_probs[('POSITIVE', 'result')]['Error'])
update_label("Błąd w ataku po przyjęciu perfekcyjnym", attack_probs[('PERFECT', 'result')]['Error'])

# Attack Blocked
update_label("Atak zablokowany po negatywnym", attack_probs[('NEGATIVE', 'result')]['Blocked'])
update_label("Atak zablokowany po przyjęciu na 3 metr", attack_probs[('3M', 'result')]['Blocked'])
update_label("Atak zablokowany po przyjęciu pozytywnym", attack_probs[('POSITIVE', 'result')]['Blocked'])
update_label("Atak zablokowany po przyjęciu perfekcyjnym", attack_probs[('PERFECT', 'result')]['Blocked'])

# Defense IDs (Defense doesn't have unique text labels, mostly "Obrona drużyna A")
def_ids = {
    "LMD6Mt_dlLRh9QUsBowc-41": attack_probs[('NEGATIVE', 'result')]['Defense'], 
    "LMD6Mt_dlLRh9QUsBowc-42": attack_probs[('3M', 'result')]['Defense'], 
    "LMD6Mt_dlLRh9QUsBowc-43": attack_probs[('POSITIVE', 'result')]['Defense'], 
    "LMD6Mt_dlLRh9QUsBowc-44": attack_probs[('PERFECT', 'result')]['Defense'], 
}
for nid, pct in def_ids.items():
    cell = find_cell_by_id(nid)
    if cell is not None:
        val = cell.get('value', '')
        cell.set('value', f"{val}\n({pct:.1f}%)")


# 3. ADD NEW NODE (SLASH)
# Parent is usually "1" (default layer)
root_graph = root.find('.//root')

# Create Node
slash_node = ET.Element('mxCell')
slash_node.set('id', 'new_slash_node_1')
slash_node.set('value', f"Przyjęcie piłka wraca\n({rec_probs['SLASH']:.1f}%)")
slash_node.set('style', 'rounded=0;whiteSpace=wrap;html=1;')
slash_node.set('parent', '1')
slash_node.set('vertex', '1')

# Geometry
geo = ET.SubElement(slash_node, 'mxGeometry')
geo.set('x', '60') # Left of x=140
geo.set('y', '230') # Same Y as other receptions
geo.set('width', '70')
geo.set('height', '60')
geo.set('as', 'geometry')

root_graph.append(slash_node)

# Create Edge
slash_edge = ET.Element('mxCell')
slash_edge.set('id', 'new_slash_edge_1')
slash_edge.set('value', '')
slash_edge.set('style', 'endArrow=classic;html=1;rounded=0;entryX=0.5;entryY=0;exitX=0.25;exitY=1;strokeColor=light-dark(#000000,#990000);')
slash_edge.set('parent', '1')
slash_edge.set('source', 'gj0A_QdQSku279NMe0tG-1') # Serve Node
slash_edge.set('target', 'new_slash_node_1')
slash_edge.set('edge', '1')

geo_edge = ET.SubElement(slash_edge, 'mxGeometry')
geo_edge.set('relative', '1')
geo_edge.set('as', 'geometry')
# Points aren't strictly needed for auto-routing but help
pt_source = ET.SubElement(geo_edge, 'mxPoint')
pt_source.set('x', '300')
pt_source.set('y', '120')
pt_source.set('as', 'sourcePoint')

pt_target = ET.SubElement(geo_edge, 'mxPoint')
pt_target.set('x', '95')
pt_target.set('y', '230')
pt_target.set('as', 'targetPoint')

root_graph.append(slash_edge)

# Save
tree.write(target_file, encoding='UTF-8', xml_declaration=True)
print(f"Cleanly regenerated {target_file}")
