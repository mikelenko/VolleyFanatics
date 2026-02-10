"""
Migration: Fix corrupted set_number values in sequence_occurrences table.

Problem: set_number was stored as numpy int64 bytes instead of native Python int.
Solution: Convert the bytes back to integer values.
"""
import sqlite3
import os
import struct

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       "data", "volley_fanatics.db")


def fix_set_numbers():
    """Fix corrupted set_number values in sequence_occurrences table."""
    print(f"Using database: {DB_PATH}")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check current state
    cursor.execute("SELECT COUNT(*) FROM sequence_occurrences WHERE typeof(set_number) = 'blob'")
    blob_count = cursor.fetchone()[0]
    print(f"Found {blob_count} rows with blob set_number values")
    
    if blob_count == 0:
        print("No corrupted values found. Exiting.")
        conn.close()
        return
    
    # Get all rows with blob values
    cursor.execute("""
        SELECT sequence_occurrence_id, set_number 
        FROM sequence_occurrences 
        WHERE typeof(set_number) = 'blob'
    """)
    rows = cursor.fetchall()
    
    fixed_count = 0
    for row_id, set_number_blob in rows:
        if isinstance(set_number_blob, bytes):
            # numpy int64 is 8 bytes, little-endian
            try:
                set_number_int = struct.unpack('<q', set_number_blob)[0]
                cursor.execute(
                    "UPDATE sequence_occurrences SET set_number = ? WHERE sequence_occurrence_id = ?",
                    (set_number_int, row_id)
                )
                fixed_count += 1
            except Exception as e:
                print(f"Error fixing row {row_id}: {e}")
    
    conn.commit()
    
    # Verify fix
    cursor.execute("SELECT COUNT(*) FROM sequence_occurrences WHERE typeof(set_number) = 'blob'")
    remaining = cursor.fetchone()[0]
    
    print(f"Fixed {fixed_count} rows")
    print(f"Remaining blob values: {remaining}")
    
    # Show sample of fixed data
    cursor.execute("SELECT sequence_occurrence_id, set_number FROM sequence_occurrences LIMIT 5")
    print("Sample data after fix:")
    for row in cursor.fetchall():
        print(f"  {row}")
    
    conn.close()
    print("Migration complete!")


if __name__ == '__main__':
    fix_set_numbers()
