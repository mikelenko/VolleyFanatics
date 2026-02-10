"""
Migration: Rename admin_users.id to admin_user_id

Changes:
1. Rename 'id' to 'admin_user_id' in admin_users table
"""

import sqlite3
import os

DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    'data', 'volley_fanatics.db'
)


def run_migration():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("Starting admin_users table migration...")
    
    # Step 1: Get current schema
    cursor.execute("PRAGMA table_info(admin_users)")
    columns = cursor.fetchall()
    print(f"Current columns: {[c[1] for c in columns]}")
    
    # Step 2: Create new table with renamed column
    print("Creating new table with admin_user_id...")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_users_new (
            admin_user_id INTEGER PRIMARY KEY NOT NULL,
            username VARCHAR(80) NOT NULL UNIQUE,
            password_hash VARCHAR(256) NOT NULL,
            created_at DATETIME
        )
    """)
    
    # Step 3: Copy data from old table to new
    print("Copying data to new table...")
    cursor.execute("""
        INSERT INTO admin_users_new 
        (admin_user_id, username, password_hash, created_at)
        SELECT 
            id, username, password_hash, created_at
        FROM admin_users
    """)
    
    rows_copied = cursor.rowcount
    print(f"Copied {rows_copied} rows")
    
    # Step 4: Drop old table and rename new one
    print("Replacing old table...")
    cursor.execute("DROP TABLE admin_users")
    cursor.execute("ALTER TABLE admin_users_new RENAME TO admin_users")
    
    conn.commit()
    conn.close()
    
    print("Migration completed successfully!")
    print("Renamed: id -> admin_user_id")


if __name__ == '__main__':
    run_migration()
