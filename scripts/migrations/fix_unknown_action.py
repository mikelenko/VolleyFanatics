"""Migration: Rename UNKNOWN action_type to POINT_SCORED"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'volley_fanatics.db')

def migrate():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Count before
    c.execute("SELECT COUNT(*) FROM events WHERE action_type = 'UNKNOWN'")
    before = c.fetchone()[0]
    print(f"UNKNOWN before: {before}")
    
    # Update
    c.execute("UPDATE events SET action_type = 'POINT_SCORED' WHERE action_type = 'UNKNOWN'")
    conn.commit()
    
    print(f"Updated {c.rowcount} rows")
    
    # Verify
    c.execute("SELECT COUNT(*) FROM events WHERE action_type = 'UNKNOWN'")
    after = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM events WHERE action_type = 'POINT_SCORED'")
    point_scored = c.fetchone()[0]
    
    print(f"UNKNOWN after: {after}")
    print(f"POINT_SCORED total: {point_scored}")
    
    conn.close()

if __name__ == "__main__":
    migrate()
