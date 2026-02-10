#!/usr/bin/env python3
"""
Migration: Add cache columns to saved_sequences table.

Adds:
- cached_occurrences (INTEGER): Number of sequence occurrences
- cached_players_json (TEXT): Top players as JSON
- cache_updated_at (DATETIME): When cache was last updated
"""

import sqlite3
import os
import sys

# Add parent dir to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'volley_fanatics.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if columns already exist
    cursor.execute("PRAGMA table_info(saved_sequences)")
    columns = [col[1] for col in cursor.fetchall()]
    
    added = []
    
    if 'cached_occurrences' not in columns:
        cursor.execute("ALTER TABLE saved_sequences ADD COLUMN cached_occurrences INTEGER DEFAULT 0")
        added.append('cached_occurrences')
    
    if 'cached_players_json' not in columns:
        cursor.execute("ALTER TABLE saved_sequences ADD COLUMN cached_players_json TEXT")
        added.append('cached_players_json')
    
    if 'cache_updated_at' not in columns:
        cursor.execute("ALTER TABLE saved_sequences ADD COLUMN cache_updated_at DATETIME")
        added.append('cache_updated_at')
    
    conn.commit()
    conn.close()
    
    if added:
        print(f"Added columns: {', '.join(added)}")
    else:
        print("Cache columns already exist")


if __name__ == '__main__':
    migrate()
