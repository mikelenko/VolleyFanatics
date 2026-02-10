"""
Migration: Add data_quality column to matches table.

Values:
- 'GOOD': Complete data, no issues
- 'INCOMPLETE': Missing data (e.g., only some sets)
- 'CORRUPTED': Severe data issues (e.g., Match 14809)
- NULL: Not yet evaluated
"""

import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def add_data_quality_column():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Add column
    try:
        cursor.execute("ALTER TABLE matches ADD COLUMN data_quality TEXT")
        print("Added data_quality column to matches")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("Column data_quality already exists")
        else:
            raise
    
    conn.commit()
    
    # Mark Match 14809 as CORRUPTED
    cursor.execute("""
        UPDATE matches 
        SET data_quality = 'CORRUPTED'
        WHERE id = 14809
    """)
    print("Marked Match 14809 as CORRUPTED")
    
    # Mark other 2025/2026 matches as GOOD (they have 98-100% accuracy)
    cursor.execute("""
        UPDATE matches 
        SET data_quality = 'GOOD'
        WHERE id IN (14803, 14804, 14805, 14806, 14807, 14808)
        AND season = '2025/2026'
    """)
    print("Marked 6 matches as GOOD")
    
    conn.commit()
    
    # Show results
    cursor.execute("""
        SELECT id, data_quality, COUNT(*) 
        FROM matches 
        WHERE season = '2025/2026'
        GROUP BY data_quality
    """)
    print("\n2025/2026 matches by data quality:")
    for row in cursor.fetchall():
        quality = row[1] if row[1] else 'NULL'
        print(f"  {quality}: {row[2]} matches")
    
    conn.close()

if __name__ == '__main__':
    add_data_quality_column()
    print("\nDone!")
