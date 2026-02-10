"""
Migration: Fix corrupted player names in sequence_occurrences table.

Problem: Some player names have corrupted diacritics (e.g., K.Čebulj -> K.°ebulj)
This was caused by HTML parsing with errors='replace' which replaces unknown chars with °.

Known corrupted names:
- K.°ebulj -> K. Cebulj (Klemen Čebulj)
- M. Kujund°ic -> M. Kujundzic (Marko Kujundžić)
- D. Chi°igoi -> D. Chitigoi (Dragoș Chițigoi)
- V. K°ykk° -> V. Kyykko (Valtteri Kyykkö)
"""
import sqlite3
import os
import sys

# Setup paths
current_dir = os.path.dirname(os.path.abspath(__file__))
scripts_dir = os.path.dirname(current_dir)  # scripts/
root_dir = os.path.dirname(scripts_dir)      # scratch/
sys.path.insert(0, root_dir)

from volley import db as volley_db

DB_PATH = volley_db.DEFAULT_DB_PATH

# Known corrections for corrupted names
# Format: corrupted_name -> correct_name
NAME_CORRECTIONS = {
    'K.°ebulj': 'K. Cebulj',
    'K.\xb0ebulj': 'K. Cebulj',  # Different encoding of the same corruption
    'M. Kujund°ic': 'M. Kujundzic',
    'M. Kujund\xb0ic': 'M. Kujundzic',
    'D. Chi°igoi': 'D. Chitigoi',
    'D. Chi\xb0igoi': 'D. Chitigoi',
    'V. K°ykk°': 'V. Kyykko',
    'V. K\xb0ykk\xb0': 'V. Kyykko',
    # New corrections (2026-01-01)
    'A. Rohozhyn': 'A. Rohozyn',  # Alternative transliteration from Cyrillic
    'Krzysiek': 'B. Krzysiek',    # Missing first initial
}

# Pattern-based corrections (use LIKE matching)
# These catch variants with diacritics or encoding issues
PATTERN_CORRECTIONS = [
    # (table, column, pattern_with_wildcards, correct_name)
    ('events', 'player_name', '%ebulj%', 'K. Cebulj'),
    ('players', 'name', '%ebulj%', 'K. Cebulj'),
]

def fix_corrupted_names():
    """Fix all corrupted player names in the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Fixing corrupted player names...")
    print("-" * 50)
    
    # Fix in sequence_occurrences (may not have player_name column in newer schema)
    try:
        for corrupted, correct in NAME_CORRECTIONS.items():
            cursor.execute(
                "UPDATE sequence_occurrences SET player_name = ? WHERE player_name = ?",
                (correct, corrupted)
            )
            if cursor.rowcount > 0:
                print(f"  sequence_occurrences: '{corrupted}' -> '{correct}' ({cursor.rowcount} rows)")
    except sqlite3.OperationalError:
        pass  # Column doesn't exist
    
    # Fix in players table
    for corrupted, correct in NAME_CORRECTIONS.items():
        cursor.execute(
            "UPDATE players SET name = ? WHERE name = ?",
            (correct, corrupted)
        )
        if cursor.rowcount > 0:
            print(f"  players: '{corrupted}' -> '{correct}' ({cursor.rowcount} rows)")
    
    # Fix in events table (player_name column if it exists)
    try:
        for corrupted, correct in NAME_CORRECTIONS.items():
            cursor.execute(
                "UPDATE events SET player_name = ? WHERE player_name = ?",
                (correct, corrupted)
            )
            if cursor.rowcount > 0:
                print(f"  events: '{corrupted}' -> '{correct}' ({cursor.rowcount} rows)")
    except sqlite3.OperationalError:
        pass  # Column doesn't exist
    
    # Pattern-based corrections (for diacritics that vary)
    print("\n  Pattern-based corrections:")
    for table, column, pattern, correct_name in PATTERN_CORRECTIONS:
        try:
            # First check how many rows match
            cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} LIKE ? AND {column} != ?", 
                          (pattern, correct_name))
            count = cursor.fetchone()[0]
            
            if count > 0:
                # Get old values for logging
                cursor.execute(f"SELECT DISTINCT {column} FROM {table} WHERE {column} LIKE ? AND {column} != ?", 
                              (pattern, correct_name))
                old_values = [r[0] for r in cursor.fetchall()]
                
                cursor.execute(f"UPDATE {table} SET {column} = ? WHERE {column} LIKE ? AND {column} != ?",
                              (correct_name, pattern, correct_name))
                print(f"    {table}.{column}: {old_values} -> '{correct_name}' ({cursor.rowcount} rows)")
        except sqlite3.OperationalError:
            pass  # Table/column doesn't exist
    
    conn.commit()
    conn.close()
    print("-" * 50)
    print("Done!")

if __name__ == "__main__":
    fix_corrupted_names()
