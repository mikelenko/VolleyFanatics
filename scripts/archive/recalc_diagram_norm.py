import sqlite3
import pandas as pd
import re

conn = sqlite3.connect('data/volley_fanatics.db')

print("=== Prawdopodobieństwa (Znormalizowane do Diagramu) ===\n")

# Load events
events_df = pd.read_sql("""
    SELECT id, match_id, set_number, rally_number, team_id, action_type, result, vis_class, description
    FROM events
    ORDER BY match_id, set_number, rally_number, id
""", conn)

# 1. RECEPTION DISTRIBUTION (Sum = 100% of Receptions, ignoring Service Errors)
print("\n--- Rozkład Przyjęcia (Suma = 100% zdarzeń RECEPTION) ---")
receptions = events_df[events_df['action_type'] == 'RECEPTION'].copy()

def get_rec_quality(row):
    desc = str(row['description']).lower() if pd.notna(row['description']) else ''
    if row['result'] == 'ERROR': return 'ERROR' # "Przyjęcie błąd"
    if '3 metr' in desc or '3m' in desc: return '3M' # "Przyjęcie na 3 metr"
    if row['result'] == 'PERFECT': return 'PERFECT' # "Przyjęcie perfekcyjne"
    if row['result'] == 'POSITIVE': return 'POSITIVE' # "Przyjęcie pozytywne"
    if row['result'] == 'NEGATIVE': return 'NEGATIVE' # "Przyjęcie negatywne"
    return 'OTHER'

receptions['quality'] = receptions.apply(get_rec_quality, axis=1)

# Filter out OTHER if not in diagram? Or include?
# Diagram has: Negative, Positive, Perfect, 3M, Error.
# We should drop OTHER or map it to something to ensure cleaner stats.
# Let's see how huge OTHER is.
total_receptions = len(receptions)
rec_counts = receptions['quality'].value_counts()

# We will normalize probabilities to the sum of the 5 categories in the diagram
diagram_categories = ['NEGATIVE', 'POSITIVE', 'PERFECT', '3M', 'ERROR']
diagram_sum = rec_counts[diagram_categories].sum()

print(f"Total Receptions matching diagram: {diagram_sum} (out of {total_receptions})")

rec_probs = {}
for cat in diagram_categories:
    count = rec_counts.get(cat, 0)
    pct = count / diagram_sum * 100
    rec_probs[cat] = pct
    print(f"  {cat}: {count} ({pct:.1f}%)")


# 2. UPDATE XML with new normalized stats
replacements = {
    "Przyjęcie negatywne drużyna B": f" ({rec_probs['NEGATIVE']:.1f}%)",
    "Przyjęcie na 3 metr drużyna B": f" ({rec_probs['3M']:.1f}%)",
    "Przyjęcie pozytywne drużyna B": f" ({rec_probs['POSITIVE']:.1f}%)",
    "Przyjęcie perfekcyjne drużyna B": f" ({rec_probs['PERFECT']:.1f}%)",
    "Przyjęcie błąd drużyna B": f" ({rec_probs['ERROR']:.1f}%)",
}

# Attack Logic remains the same (percentages relative to parent node are correct)
# But we need to define the percentages for the flow
# P(Outcome | Reception) - this was calculated correctly before (e.g. 27.9% of Negative -> Point)

# We will re-run the attack calc just to be sure
# Map rally -> reception quality
rally_quality_map = {}
for _, row in receptions.iterrows():
    key = (row['match_id'], row['set_number'], row['rally_number'])
    rally_quality_map[key] = row['quality']

attacks = events_df[events_df['action_type'] == 'ATTACK'].copy()
results_list = []

for _, atk in attacks.iterrows():
    key = (atk['match_id'], atk['set_number'], atk['rally_number'])
    rec_qual = rally_quality_map.get(key)
    if not rec_qual: continue
    
    vis = str(atk['vis_class'])
    res = str(atk['result'])
    
    outcome = 'OBRONA'
    if res == 'POINT' or 'POINT' in vis: outcome = 'PUNKT'
    elif res == 'ERROR' or 'ERROR' in vis: outcome = 'BŁĄD'
    elif res == 'BLOCKED' or 'BLOCKED' in vis: outcome = 'ZABLOKOWANY'
    
    results_list.append({'Reception': rec_qual, 'Outcome': outcome})

results_df = pd.DataFrame(results_list)

# Calculate Outcomes
attack_probs = {} # (Rec, Outcome) -> Pct
outcomes_map = {
    'BŁĄD': 'error', # Key in diagram label map
    'ZABLOKOWANY': 'blocked',
    'OBRONA': 'defense'
}

for rec in ['NEGATIVE', '3M', 'POSITIVE', 'PERFECT']:
    subset = results_df[results_df['Reception'] == rec]
    total = len(subset)
    if total == 0: continue
    
    counts = subset['Outcome'].value_counts()
    for out_key, out_type in outcomes_map.items():
        cnt = counts.get(out_key, 0)
        pct = cnt / total * 100
        attack_probs[(rec, out_type)] = pct

# Map Attack Probabilities to Diagram Labels
# Note: Defense outcome doesn't have a specific label like "Defense", it goes to "Bloc/Defense A"
# But blocked/error have labels.

# Error Labels
replacements["Błąd w ataku po negatywnym przyjęciu drużyna B"] = f" ({attack_probs[('NEGATIVE', 'error')]:.1f}%)"
replacements["Błąd w ataku po przyjęciu na 3 metr drużyna B"] = f" ({attack_probs[('3M', 'error')]:.1f}%)"
replacements["Błąd w ataku po przyjęciu pozytywnym drużyna B"] = f" ({attack_probs[('POSITIVE', 'error')]:.1f}%)"
replacements["Błąd w ataku po przyjęciu perfekcyjnym drużyna B"] = f" ({attack_probs[('PERFECT', 'error')]:.1f}%)"

# Blocked Labels
replacements["Atak zablokowany po negatywnym przyjęciu drużyna B"] = f" ({attack_probs[('NEGATIVE', 'blocked')]:.1f}%)"
replacements["Atak zablokowany po przyjęciu na 3 metr drużyna B"] = f" ({attack_probs[('3M', 'blocked')]:.1f}%)"
replacements["Atak zablokowany po przyjęciu pozytywnym drużyna B"] = f" ({attack_probs[('POSITIVE', 'blocked')]:.1f}%)"
replacements["Atak zablokowany po przyjęciu perfekcyjnym drużyna B"] = f" ({attack_probs[('PERFECT', 'blocked')]:.1f}%)"

# Defense IDs (same as before)
id_replacements = {
    "LMD6Mt_dlLRh9QUsBowc-41": f" ({attack_probs[('NEGATIVE', 'defense')]:.1f}%)", 
    "LMD6Mt_dlLRh9QUsBowc-42": f" ({attack_probs[('3M', 'defense')]:.1f}%)", 
    "LMD6Mt_dlLRh9QUsBowc-43": f" ({attack_probs[('POSITIVE', 'defense')]:.1f}%)", 
    "LMD6Mt_dlLRh9QUsBowc-44": f" ({attack_probs[('PERFECT', 'defense')]:.1f}%)", 
}

# Apply to file
source_file = "Przepływ zagrań v1.drawio.xml"
target_file = "Przepływ zagrań v1_stats.drawio.xml"

with open(source_file, 'r', encoding='utf-8') as f:
    content = f.read()

# Helper to clean previous stats if re-running
# We assume source is clean v1.
# But if it's not, we just append. Draw.io handles duplicate text ok usually, but best to be clean.

for key, val in replacements.items():
    new_label = f"{key}&lt;br&gt;{val}"
    content = content.replace(f'value="{key}"', f'value="{new_label}"')

for node_id, percentage in id_replacements.items():
    pattern = re.compile(f'(<mxCell[^>]*id="{node_id}"[^>]*>)')
    match = pattern.search(content)
    if match:
        tag = match.group(1)
        if 'value="' in tag:
             def replace_val(m):
                 val_content = m.group(1)
                 if "&gt;" in val_content: 
                     return f'value="{val_content}&lt;br&gt;{percentage}"'
                 else:
                     return f'value="{val_content} {percentage}"'
             new_tag = re.sub(r'value="([^"]*)"', replace_val, tag)
             content = content.replace(tag, new_tag)

with open(target_file, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"Updated {target_file} with normalized stats.")
conn.close()
