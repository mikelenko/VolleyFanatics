-- VolleyFanatics Database Schema (PostgreSQL)

-- 1. Users & Subscriptions (B2C Model)
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'USER', -- 'USER', 'ADMIN'
    subscription_plan VARCHAR(50) DEFAULT 'FREE', -- 'FREE', 'PRO'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Core Entities
CREATE TABLE teams (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    external_id VARCHAR(100) UNIQUE, -- ID from PlusLiga/Source
    logo_url VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE players (
    id SERIAL PRIMARY KEY,
    team_id INTEGER REFERENCES teams(id),
    name VARCHAR(255) NOT NULL,
    external_id VARCHAR(100), -- ID from PlusLiga/Source
    position VARCHAR(50), -- 'OH', 'OP', 'MB', 'S', 'L'
    jersey_number INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Match Data
CREATE TABLE matches (
    id SERIAL PRIMARY KEY,
    home_team_id INTEGER REFERENCES teams(id),
    away_team_id INTEGER REFERENCES teams(id),
    date TIMESTAMP NOT NULL,
    status VARCHAR(50), -- 'SCHEDULED', 'LIVE', 'FINISHED'
    external_id VARCHAR(100) UNIQUE, -- ID from PlusLiga
    result_home INTEGER DEFAULT 0,
    result_away INTEGER DEFAULT 0,
    phase VARCHAR(100), -- 'Regular', 'Play-Off', etc.
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sets (
    id SERIAL PRIMARY KEY,
    match_id INTEGER REFERENCES matches(id) ON DELETE CASCADE,
    set_number INTEGER NOT NULL,
    score_home INTEGER DEFAULT 0,
    score_away INTEGER DEFAULT 0,
    duration_minutes INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(match_id, set_number)
);

-- 4. Live Events (The "Gold Mine")
-- Stores every single action parsed from the live ticker/API
CREATE TABLE events (
    id SERIAL PRIMARY KEY,
    match_id INTEGER REFERENCES matches(id) ON DELETE CASCADE,
    set_number INTEGER NOT NULL,
    
    -- Who did it?
    player_id INTEGER REFERENCES players(id),
    team_id INTEGER REFERENCES teams(id),
    
    -- What happened?
    action_type VARCHAR(50), -- 'ATTACK', 'BLOCK', 'SERVE', 'RECEPTION', 'SET'
    result VARCHAR(50), -- 'POINT', 'ERROR', 'PERFECT', 'POSITIVE', 'NEGATIVE'
    
    -- Context
    score_home_at_time INTEGER,
    score_away_at_time INTEGER,
    description TEXT, -- Raw text from source if needed
    
    -- VIS Classification
    vis_class TEXT,    -- Classification name, e.g. 'ATTACK_POINT_HIGH', 'DIG_PERFECT'
    vis_weight REAL,   -- Impact score value, e.g. 0.26, -0.95
    
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Derived Metrics (For fast read access)
-- Example: Daily updated stats for players
CREATE TABLE player_stats_daily (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id),
    match_id INTEGER REFERENCES matches(id),
    
    points_total INTEGER DEFAULT 0,
    aces INTEGER DEFAULT 0,
    blocks INTEGER DEFAULT 0,
    attacks_kill INTEGER DEFAULT 0,
    attacks_error INTEGER DEFAULT 0,
    attacks_total INTEGER DEFAULT 0,
    
    -- Custom Metrics
    fantasy_points DECIMAL(10, 2) DEFAULT 0.0,
    clutch_index DECIMAL(5, 2) DEFAULT 0.0,
    
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Zapisane Sekwencje (Saved Sequences)
-- Przechowuje nazwane sekwencje zdefiniowane przez użytkowników
CREATE TABLE saved_sequences (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,           -- Unikalna nazwa sekwencji
    category TEXT,                        -- Kategoria (np. "Atak", "Przyjęcie")
    steps_json TEXT NOT NULL,             -- Kroki jako JSON
    is_public BOOLEAN DEFAULT 1,          -- 1 = publiczna, 0 = prywatna
    user_id INTEGER,                      -- NULL = systemowa, lub ID użytkownika
    parent_sequence_id INTEGER DEFAULT NULL, -- Parent sequence for hierarchical organization
    -- Cache columns for performance
    cached_occurrences INTEGER DEFAULT 0, -- Liczba wystąpień (cached)
    cached_players_json TEXT,             -- Top zawodnicy jako JSON (cached)
    cache_updated_at DATETIME,            -- Kiedy cache było aktualizowane
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_sequence_id) REFERENCES saved_sequences(id) ON DELETE SET NULL
);
