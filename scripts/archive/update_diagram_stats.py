import re

# Mapping of label substrings to percentages to append
# We use partial matching to identify the nodes
replacements = {
    # Reception
    "Przyjęcie negatywne drużyna B": " (17.0%)",
    "Przyjęcie na 3 metr drużyna B": " (16.8%)",
    "Przyjęcie pozytywne drużyna B": " (18.7%)",
    "Przyjęcie perfekcyjne drużyna B": " (13.8%)",
    "Przyjęcie błąd drużyna B": " (5.7%)",
    
    # Outcomes - Error
    "Błąd w ataku po negatywnym przyjęciu drużyna B": " (5.2%)",
    "Błąd w ataku po przyjęciu na 3 metr drużyna B": " (4.0%)",
    "Błąd w ataku po przyjęciu pozytywnym drużyna B": " (3.6%)",
    "Błąd w ataku po przyjęciu perfekcyjnym drużyna B": " (3.3%)",
    
    # Outcomes - Blocked
    "Atak zablokowany po negatywnym przyjęciu drużyna B": " (6.6%)",
    "Atak zablokowany po przyjęciu na 3 metr drużyna B": " (5.9%)",
    "Atak zablokowany po przyjęciu pozytywnym drużyna B": " (4.7%)",
    "Atak zablokowany po przyjęciu perfekcyjnym drużyna B": " (4.4%)",
}

# Special handling for "Obrona drużyna A" nodes by ID because the label is identical
# Map ID -> Percentage
# Using IDs identified from XML analysis
id_replacements = {
    "LMD6Mt_dlLRh9QUsBowc-41": " (60.3%)", # Negative path
    "LMD6Mt_dlLRh9QUsBowc-42": " (57.0%)", # 3M path
    "LMD6Mt_dlLRh9QUsBowc-43": " (56.4%)", # Positive path
    "LMD6Mt_dlLRh9QUsBowc-44": " (56.2%)", # Perfect path
}

source_file = "Przepływ zagrań v1.drawio.xml"
target_file = "Przepływ zagrań v1_stats.drawio.xml"

with open(source_file, 'r', encoding='utf-8') as f:
    content = f.read()

# Apply label replacements
for key, val in replacements.items():
    # Value in XML is often html escaped, or plain.
    # We look for value="Key..."
    # We want to replace it with value="Key...&#10;Val" or similar
    # Since html=1 is used, we can use &lt;br&gt;
    
    # Pattern: value="...Key..."
    # We use regex to ensure we touch the value attribute
    # We simply replace the exact string occurrence if it's unique enough
    if key in content:
        # Check if it looks like inside a value attribute?
        # Draw.io xml often has value="Text"
        # We'll stick to simple replacement for the label part
        new_label = f"{key}&lt;br&gt;{val}"
        content = content.replace(f'value="{key}"', f'value="{new_label}"')
        content = content.replace(f'value="{key}&quot;', f'value="{new_label}&quot;') # Handle potential double quotes escaping if any

print("Applied label replacements.")

# Apply ID based replacements
# Finding <mxCell ... id="ID" ... value="Text" ...>
# Regex is needed because attributes order varies
for node_id, percentage in id_replacements.items():
    # Construct a regex to find the cell with this ID
    # We want to insert the percentage into its value
    # Looking for: id="NODE_ID" followed by value="SOMETHING" or value="SOMETHING" followed by id="NODE_ID"
    
    # Simpler approach: Find the mxcCell tag with the ID, extract it, modify value, put it back
    pattern = re.compile(f'(<mxCell[^>]*id="{node_id}"[^>]*>)')
    match = pattern.search(content)
    if match:
        tag = match.group(1)
        if 'value="' in tag:
            # Modify value inside the tag
             def replace_val(m):
                 val_content = m.group(1)
                 # Check if div/span is involved (sometimes Draw.io wraps text)
                 if "&gt;" in val_content: # HTML encoded
                     return f'value="{val_content}&lt;br&gt;{percentage}"'
                 else:
                     return f'value="{val_content} {percentage}"'
            
             new_tag = re.sub(r'value="([^"]*)"', replace_val, tag)
             content = content.replace(tag, new_tag)
             print(f"Updated node {node_id} with {percentage}")

with open(target_file, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"saved to {target_file}")
