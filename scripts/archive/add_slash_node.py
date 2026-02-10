import sqlite3
import pandas as pd
import re
import uuid

conn = sqlite3.connect('data/volley_fanatics.db')

print("=== Prawdopodobieństwa z 'Piłka wraca' (Slash) ===\n")

# Load events
events_df = pd.read_sql("""
    SELECT id, result, description, action_type
    FROM events
    WHERE action_type = 'RECEPTION'
""", conn)

def get_rec_quality(row):
    desc = str(row['description']).lower() if pd.notna(row['description']) else ''
    if 'pilka wraca' in desc or 'piłka wraca' in desc: return 'SLASH'
    if row['result'] == 'ERROR': return 'ERROR'
    if '3 metr' in desc or '3m' in desc: return '3M'
    if row['result'] == 'PERFECT': return 'PERFECT'
    if row['result'] == 'POSITIVE': return 'POSITIVE'
    if row['result'] == 'NEGATIVE': return 'NEGATIVE'
    return 'OTHER'

events_df['quality'] = events_df.apply(get_rec_quality, axis=1)

# Count stats
rec_counts = events_df['quality'].value_counts()
wanted_cats = ['NEGATIVE', 'POSITIVE', 'PERFECT', '3M', 'ERROR', 'SLASH']
total_diagram = rec_counts[wanted_cats].sum()

print(f"Total Diagram Receptions: {total_diagram}")
rec_probs = {}
for cat in wanted_cats:
    cnt = rec_counts.get(cat, 0)
    pct = cnt / total_diagram * 100
    rec_probs[cat] = pct
    print(f"  {cat}: {cnt} ({pct:.1f}%)")

conn.close()

# XML Update
source_file = "Przepływ zagrań v1.drawio.xml" # Start from clean v1 again to avoid overlay
target_file = "Przepływ zagrań v1_stats.drawio.xml"

with open(source_file, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update existing labels with new percentages
replacements = {
    "Przyjęcie negatywne drużyna B": f" ({rec_probs['NEGATIVE']:.1f}%)",
    "Przyjęcie na 3 metr drużyna B": f" ({rec_probs['3M']:.1f}%)",
    "Przyjęcie pozytywne drużyna B": f" ({rec_probs['POSITIVE']:.1f}%)",
    "Przyjęcie perfekcyjne drużyna B": f" ({rec_probs['PERFECT']:.1f}%)",
    "Przyjęcie błąd drużyna B": f" ({rec_probs['ERROR']:.1f}%)",
}

for key, val in replacements.items():
    new_label = f"{key}&lt;br&gt;{val}"
    content = content.replace(f'value="{key}"', f'value="{new_label}"')

# 2. Add SLASH Node
# Find "Przyjęcie błąd" node to clone
# id="gj0A_QdQSku279NMe0tG-13" x="140" y="230"
# We want to place SLASH at x="60" y="230" (Left of Error)

slash_pct = f"{rec_probs['SLASH']:.1f}%"
slash_label = f"Przyjęcie piłka wraca drużyna B&lt;br&gt; ({slash_pct})"
slash_id = "generated_slash_node_1"
slash_edge_id = "generated_slash_edge_1"
start_node_id = "gj0A_QdQSku279NMe0tG-1"    # Serwis A

# XML Snippet for Node
slash_node_xml = f'''        <mxCell id="{slash_id}" parent="1" style="rounded=0;whiteSpace=wrap;html=1;" value="{slash_label}" vertex="1">
          <mxGeometry height="60" width="70" x="60" y="230" as="geometry" />
        </mxCell>'''

# XML Snippet for Edge (Connect Serve -> Slash)
# Target is slash_id
# Source is start_node_id
# Coordinates roughly: Start (275+60=335, 100) -> Target (95, 230)
slash_edge_xml = f'''        <mxCell id="{slash_edge_id}" edge="1" parent="1" source="{start_node_id}" target="{slash_id}" style="endArrow=classic;html=1;rounded=0;exitX=0.25;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;strokeColor=light-dark(#000000,#990000);" value="">
          <mxGeometry height="50" relative="1" width="50" as="geometry">
            <mxPoint x="300" y="120" as="sourcePoint" />
            <mxPoint x="95" y="230" as="targetPoint" />
          </mxGeometry>
        </mxCell>'''

# Insert before closing </root>
last_cell_end = content.rfind('</root>')
if last_cell_end != -1:
    content = content[:last_cell_end] + slash_node_xml + "\n" + slash_edge_xml + "\n" + content[last_cell_end:]

with open(target_file, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"Updated {target_file} with Slash node and normalized stats.")
