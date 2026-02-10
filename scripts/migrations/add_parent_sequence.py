"""
Migration: Add parent_sequence_id to saved_sequences table
Enables hierarchical organization of sequences
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'volley_fanatics.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Add parent_sequence_id column
        cursor.execute("""
            ALTER TABLE saved_sequences 
            ADD COLUMN parent_sequence_id INTEGER DEFAULT NULL
        """)
        
        print("Column parent_sequence_id added successfully")
        
        # Note: SQLite doesn't support adding FOREIGN KEY constraints to existing tables
        # The constraint will be enforced in new schema recreations
        # For now, we just have the column
        
        conn.commit()
        print("Migration completed successfully!")
        
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            print("Column parent_sequence_id already exists, skipping...")
        else:
            raise
    finally:
        conn.close()

if __name__ == '__main__':
    migrate()
