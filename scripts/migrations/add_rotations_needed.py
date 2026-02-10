"""
Migration to add rotations_needed column to simple_rotations table.
"""

import sqlite3

DB_PATH = 'data/volley_fanatics.db'

def add_rotations_needed_column():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Add column
    try:
        cursor.execute("ALTER TABLE simple_rotations ADD COLUMN rotations_needed INTEGER DEFAULT 0")
        print("Added rotations_needed column to simple_rotations")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("Column rotations_needed already exists")
        else:
            raise
    
    conn.commit()
    
    # Recreate VIEW to include new column
    cursor.execute("DROP VIEW IF EXISTS simple_rotations_readable")
    
    cursor.execute("""
        CREATE VIEW simple_rotations_readable AS
        SELECT 
            sr.id,
            sr.match_id,
            sr.match_external_id,
            sr.set_number,
            sr.rally_number,
            sr.team_id,
            t.name as team_name,
            sr.serving_player_id,
            p_server.name as server_name,
            sr.p1, p1.name as p1_name,
            sr.p2, p2.name as p2_name,
            sr.p3, p3.name as p3_name,
            sr.p4, p4.name as p4_name,
            sr.p5, p5.name as p5_name,
            sr.p6, p6.name as p6_name,
            sr.validation,
            sr.is_serving,
            sr.rotations_needed,
            sr.season
        FROM simple_rotations sr
        LEFT JOIN teams t ON sr.team_id = t.id
        LEFT JOIN players p_server ON sr.serving_player_id = p_server.id
        LEFT JOIN players p1 ON sr.p1 = p1.id
        LEFT JOIN players p2 ON sr.p2 = p2.id
        LEFT JOIN players p3 ON sr.p3 = p3.id
        LEFT JOIN players p4 ON sr.p4 = p4.id
        LEFT JOIN players p5 ON sr.p5 = p5.id
        LEFT JOIN players p6 ON sr.p6 = p6.id
    """)
    
    print("Recreated simple_rotations_readable VIEW with rotations_needed column")
    
    conn.commit()
    conn.close()

if __name__ == '__main__':
    add_rotations_needed_column()
    print("Done!")
