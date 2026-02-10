"""
Migration: Add dominant_step_index to saved_sequences table.

This column specifies which step in the sequence is the "dominant" one,
meaning which player to track for statistics.

- 0 = first step (default, backwards compatible)
- 1 = second step, etc.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'volley_fanatics.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if column already exists
    cursor.execute("PRAGMA table_info(saved_sequences)")
    columns = [info[1] for info in cursor.fetchall()]
    
    if 'dominant_step_index' in columns:
        print("Column 'dominant_step_index' already exists.")
        conn.close()
        return
    
    # Add the column
    print("Adding 'dominant_step_index' column to saved_sequences...")
    cursor.execute("""
        ALTER TABLE saved_sequences 
        ADD COLUMN dominant_step_index INTEGER DEFAULT 0
    """)
    
    conn.commit()
    conn.close()
    print("Migration completed successfully.")

if __name__ == "__main__":
    migrate()
