import sqlite3

def find_player_id(cursor, name, team_id, number=None):
    """
    Finds a player ID using matching strategies (in priority order):
    1. Match by jersey number and team (MOST RELIABLE - numbers are unique per team).
    2. Exact match by name and team.
    3. Case-insensitive match by name and team.
    4. Abbreviated match (e.g. "T.Fornal" matches "Tomasz Fornal").
    """
    if not name or name == "System":
        return None

    # 1. Match by jersey number FIRST (most reliable - unique per team)
    if number:
        cursor.execute("SELECT id, name FROM players WHERE team_id = ? AND jersey_number = ?", (team_id, number))
        row = cursor.fetchone()
        if row:
            # Jersey number matched - this is reliable, return immediately
            return row['id']

    # 2. Exact match by name
    cursor.execute("SELECT id, name FROM players WHERE team_id = ? AND name = ?", (team_id, name))
    row = cursor.fetchone()
    if row:
        return row['id']

    # 3. Case-insensitive match
    cursor.execute("SELECT id, name FROM players WHERE team_id = ? AND name LIKE ?", (team_id, name))
    row = cursor.fetchone()
    if row:
        return row['id']

    # 4. Abbreviated match
    # Check if input is abbreviated (e.g. "T.Fornal")
    if '.' in name:
        parts = name.split('.')
        if len(parts) >= 2:
            initial = parts[0].strip()
            surname = parts[-1].strip()
            # Search for players in this team with matching surname and initial
            cursor.execute("SELECT id, name FROM players WHERE team_id = ? AND name LIKE ?", (team_id, f"%{surname}"))
            candidates = cursor.fetchall()
            for cand in candidates:
                cand_parts = cand['name'].split()
                if len(cand_parts) >= 2:
                    cand_initial = cand_parts[0][0]
                    if cand_initial.lower() == initial.lower():
                        return cand['id']
    
    # Check if DB has abbreviated name and input is full name
    parts = name.split()
    if len(parts) >= 2:
        initial = parts[0][0]
        surname = parts[-1]
        abbrev_1 = f"{initial}.{surname}"
        abbrev_2 = f"{initial}. {surname}"
        cursor.execute("SELECT id, name FROM players WHERE team_id = ? AND (name = ? OR name = ?)", (team_id, abbrev_1, abbrev_2))
        row = cursor.fetchone()
        if row:
            return row['id']

    return None

