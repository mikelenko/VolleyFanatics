"""
Delete events data for all seasons except 2025/2026.
"""

import sqlite3

DB_PATH = 'data/volley_fanatics.db'

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Get count before deletion
cursor.execute("""
    SELECT COUNT(*) FROM events e
    JOIN matches m ON e.match_id = m.id
    WHERE m.season != '2025/2026' OR m.season IS NULL
""")
count_before = cursor.fetchone()[0]

print(f"Events to delete: {count_before}")

# Delete events for matches not in 2025/2026 season
cursor.execute("""
    DELETE FROM events 
    WHERE match_id IN (
        SELECT id FROM matches 
        WHERE season != '2025/2026' OR season IS NULL
    )
""")

events_deleted = cursor.rowcount
print(f"Deleted {events_deleted} events")

# Delete lineups
cursor.execute("""
    DELETE FROM set_lineups 
    WHERE match_id IN (
        SELECT id FROM matches 
        WHERE season != '2025/2026' OR season IS NULL
    )
""")

lineups_deleted = cursor.rowcount
print(f"Deleted {lineups_deleted} lineups")

# Delete rotations
cursor.execute("""
    DELETE FROM simple_rotations 
    WHERE match_id IN (
        SELECT id FROM matches 
        WHERE season != '2025/2026' OR season IS NULL
    )
""")

rotations_deleted = cursor.rowcount
print(f"Deleted {rotations_deleted} rotations")

conn.commit()

# Show remaining data
cursor.execute("SELECT COUNT(*) FROM events")
events_remaining = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM set_lineups")
lineups_remaining = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM simple_rotations")
rotations_remaining = cursor.fetchone()[0]

print(f"\nRemaining data:")
print(f"  Events: {events_remaining}")
print(f"  Lineups: {lineups_remaining}")
print(f"  Rotations: {rotations_remaining}")

conn.close()
print("\nDone!")
