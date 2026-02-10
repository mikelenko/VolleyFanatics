"""
Fix match_external_id in simple_rotations table.
Currently it has matches.id, but should have matches.match_url_id.
"""

import sqlite3

DB_PATH = 'data/volley_fanatics.db'

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Check current state
cursor.execute("""
    SELECT COUNT(*) FROM simple_rotations sr
    JOIN matches m ON sr.match_id = m.id
    WHERE sr.match_external_id != m.match_url_id
""")
wrong_count = cursor.fetchone()[0]

print(f"Rows with incorrect match_external_id: {wrong_count}")

if wrong_count > 0:
    # Fix: Update match_external_id to use match_url_id from matches
    cursor.execute("""
        UPDATE simple_rotations
        SET match_external_id = (
            SELECT match_url_id 
            FROM matches 
            WHERE matches.id = simple_rotations.match_id
        )
        WHERE EXISTS (
            SELECT 1 FROM matches 
            WHERE matches.id = simple_rotations.match_id
        )
    """)
    
    updated = cursor.rowcount
    conn.commit()
    print(f"Updated {updated} rows")
    
    # Verify
    cursor.execute("""
        SELECT COUNT(*) FROM simple_rotations sr
        JOIN matches m ON sr.match_id = m.id
        WHERE sr.match_external_id != m.match_url_id
    """)
    remaining = cursor.fetchone()[0]
    print(f"Remaining incorrect rows: {remaining}")
    
    # Show sample
    cursor.execute("""
        SELECT sr.match_id, sr.match_external_id, m.match_url_id
        FROM simple_rotations sr
        JOIN matches m ON sr.match_id = m.id
        LIMIT 5
    """)
    print("\nSample after fix:")
    for row in cursor.fetchall():
        print(f"  match_id={row[0]}, match_external_id={row[1]}, match_url_id={row[2]}")
else:
    print("All rows already correct!")

conn.close()
print("\nDone!")
