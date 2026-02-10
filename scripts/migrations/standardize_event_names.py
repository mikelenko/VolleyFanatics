"""
Migration: Standardize player names to SHORT format (e.g. T. Brand instead of T. Christian Brand).

This script updates player_name in the PLAYERS table to match the format used in events/match reports.
This resolves issues where events cannot be linked to players due to naming differences.

Direction: players table -> events format (short names)
"""
import sqlite3
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
                       "data", "volley_fanatics.db")

# Dictionary of Known Fixes
# Format: long_name (in players table) -> short_name (in events table)
NAME_FIXES = {
    'A. Rohozhyn': 'A. Rohozyn',
    'C. Eduardo Neves Atu': 'C. Neves Atu',
    'T. Christian Brand': 'T. Brand',
    'H. Dantas Nobrega Honorato': 'H. Honorato',
    'Q. Lester Isaacson': 'Q. Isaacson',
    # Diacritic fixes - keep as is since K. Cebulj is already short
    'K. Cebulj': 'K. Cebulj',
}

def standardize_names():
    print(f"Using database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Standardizing player names in 'players' table to SHORT format...")
    print("-" * 60)
    
    total_updated = 0
    
    for long_name, short_name in NAME_FIXES.items():
        # Check if we have players with the long name
        cursor.execute("SELECT COUNT(*) FROM players WHERE name = ?", (long_name,))
        count = cursor.fetchone()[0]
        
        if count > 0:
            cursor.execute(
                "UPDATE players SET name = ? WHERE name = ?",
                (short_name, long_name)
            )
            print(f"  Updated: '{long_name}' -> '{short_name}' ({cursor.rowcount} rows)")
            total_updated += cursor.rowcount
        else:
            print(f"  No players found with name '{long_name}' (skipping)")
            
    conn.commit()
    conn.close()
    
    print("-" * 60)
    print(f"Done. Total rows updated in 'players' table: {total_updated}")
    print("\\nNow re-run batch_sequence_analyzer.py to update sequence_occurrences.")

if __name__ == "__main__":
    standardize_names()
