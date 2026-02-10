import xml.etree.ElementTree as ET

INPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'
OUTPUT_FILE = r'C:\Users\micha\.gemini\antigravity\scratch\Przepływ zagrań v3.drawio.xml'

def rename_slash_nodes():
    tree = ET.parse(INPUT_FILE)
    root = tree.getroot()
    
    count = 0
    for cell in root.findall(".//mxCell"):
        val = cell.get('value', '')
        
        if "Punkt (Slash)" in val:
            # Preserve percentage inside ()
            # New value: Punkt z przechodzącej\n(...)
            parts = val.split('\n')
            if len(parts) > 1:
                pct = parts[1]
                new_val = f"Punkt z przechodzącej\n{pct}"
                cell.set('value', new_val)
                count += 1
                
        elif "Błąd (Slash)" in val:
            parts = val.split('\n')
            if len(parts) > 1:
                pct = parts[1]
                new_val = f"Błąd ataku A\n{pct}"
                cell.set('value', new_val)
                count += 1

    if count > 0:
        tree.write(OUTPUT_FILE, encoding='utf-8', xml_declaration=True)
        print(f"Renamed {count} Slash nodes.")
    else:
        print("No Slash nodes found to rename.")

if __name__ == "__main__":
    rename_slash_nodes()
