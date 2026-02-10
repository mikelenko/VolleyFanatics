-- VolleyFanatics Database Schema (SQLite Compatible)

-- 1. Teams
CREATE TABLE IF NOT EXISTS teams (
    team_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    team_url_id TEXT,
    logo_url TEXT,
    season TEXT,
    UNIQUE(team_url_id, season)
);

-- 2. Players
CREATE TABLE IF NOT EXISTS players (
    player_id INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id INTEGER,
    name TEXT NOT NULL,
    position TEXT,
    jersey_number INTEGER,
    season TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(team_id) REFERENCES teams(team_id)
);

-- 3. Matches
CREATE TABLE IF NOT EXISTS matches (
    match_id INTEGER PRIMARY KEY AUTOINCREMENT,
    home_team_id INTEGER,
    away_team_id INTEGER,
    date TIMESTAMP NOT NULL,
    season TEXT,
    status TEXT,
    match_url_id TEXT UNIQUE,
    result_home INTEGER DEFAULT 0,
    result_away INTEGER DEFAULT 0,
    widget_url TEXT,
    match_url TEXT,
    phase TEXT,
    stage TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    data_quality TEXT,
    FOREIGN KEY(home_team_id) REFERENCES teams(team_id),
    FOREIGN KEY(away_team_id) REFERENCES teams(team_id)
);

-- 4. Events (Live Data)
CREATE TABLE IF NOT EXISTS events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id INTEGER,
    match_external_id TEXT,
    set_number INTEGER,
    rally_number INTEGER,
    event_number_in_rally INTEGER,
    event_number_in_set INTEGER,
    player_id INTEGER,
    player_name TEXT,
    player_in_id INTEGER,
    player_in_name TEXT,
    player_out_id INTEGER,
    player_out_name TEXT,
    team_id INTEGER,
    team_name TEXT,
    action_type TEXT,
    result TEXT,
    score_home_at_time INTEGER,
    score_away_at_time INTEGER,
    description TEXT,
    timestamp NUM,
    season TEXT,
    court_side TEXT,
    FOREIGN KEY(match_id) REFERENCES matches(match_id) ON DELETE CASCADE,
    FOREIGN KEY(player_id) REFERENCES players(player_id),
    FOREIGN KEY(team_id) REFERENCES teams(team_id)
);

-- 5. Set Lineups
CREATE TABLE IF NOT EXISTS set_lineups (
    set_lineup_id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id INTEGER,
    match_external_id TEXT,
    set_number INTEGER,
    team_id INTEGER,
    player_id INTEGER,
    position INTEGER, -- 1-6
    season TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(player_id) REFERENCES players(id)
);

-- 9. Readable View for Lineups
CREATE VIEW IF NOT EXISTS set_lineups_readable AS
SELECT 
    sl.set_lineup_id,
    sl.match_id,
    sl.match_external_id,
    sl.set_number,
    sl.team_id,
    t.name as team_name,
    sl.player_id,
    p.name as player_name,
    p.position as player_position,
    p.jersey_number,
    sl.position as lineup_position,
    sl.season,
    sl.created_at
FROM set_lineups sl
LEFT JOIN teams t ON sl.team_id = t.id
LEFT JOIN players p ON sl.player_id = p.id;
