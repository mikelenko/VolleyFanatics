import sqlite3
import pandas as pd

DB_PATH = 'data/volley_fanatics.db'

def check_reception_data():
    conn = sqlite3.connect(DB_PATH)
    # Select Receptions
    df = pd.read_sql("SELECT id, result, description FROM events WHERE action_type='RECEPTION'", conn)
    conn.close()
    
    total = len(df)
    empty_result = df[df['result'].isnull() | (df['result'] == '')]
    n_empty = len(empty_result)
    
    print(f"Total Receptions: {total}")
    print(f"Missing Result: {n_empty} ({n_empty/total*100:.1f}%)")
    
    # Analyze Descriptions of those with missing results
    print("\nTop Descriptions for Receptions with Missing Result:")
    print(empty_result['description'].value_counts().head(10))
    
    # Check "3 metr" coverage
    desc_3m = df[df['description'].str.contains('3 metr', case=False, na=False)]
    n_3m = len(desc_3m)
    n_3m_empty_res = len(desc_3m[desc_3m['result'].isnull() | (desc_3m['result'] == '')])
    
    print(f"\nReceptions with '3 metr' in description: {n_3m}")
    print(f"Of these, how many have Missing Result: {n_3m_empty_res} ({n_3m_empty_res/n_3m*100:.1f}%)")

if __name__ == "__main__":
    check_reception_data()
