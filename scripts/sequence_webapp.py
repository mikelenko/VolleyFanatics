import flask
import os
import sys
import json
import sqlite3
import pandas as pd
from flask import Flask, request, jsonify, render_template_string, render_template

# Add parent directory to path for volley package
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

# Import from volley package
from volley import db as volley_db
from volley import event_utils

# Import SequenceFinder from volley package (single source of truth)
from volley.sequence_finder import SequenceFinder

# Config - using explicit absolute path (volley_db.DEFAULT_DB_PATH can vary by CWD)
DB_PATH = os.path.join(parent_dir, 'data', 'volley_fanatics.db')
print(f"Using DB: {DB_PATH}", flush=True)
app = Flask(__name__)

# Simple cache for options (avoid re-querying on every page load)
_options_cache = None
_options_cache_time = 0
CACHE_TTL = 300  # 5 minut - opcje (action_types, teams, etc.) rzadko się zmieniają

# Cached SequenceFinder instance (avoids reloading 225k events on every request)
_finder_instance = None
_finder_cache_time = 0
FINDER_CACHE_TTL = 600  # 10 minut - unika ponownego ładowania 147k events

def get_finder():
    """Get cached SequenceFinder instance. Lazy-loaded and cached for performance."""
    global _finder_instance, _finder_cache_time
    import time
    
    # Return cached version if still valid
    if _finder_instance is not None and (time.time() - _finder_cache_time) < FINDER_CACHE_TTL:
        return _finder_instance
    
    print("Loading SequenceFinder (cache miss)...", flush=True)
    _finder_instance = SequenceFinder(DB_PATH)
    _finder_cache_time = time.time()
    print(f"SequenceFinder loaded: {len(_finder_instance.events)} events", flush=True)
    return _finder_instance

def get_valid_options():
    """Fetch unique action_type and result combinations from DB. Cached for performance."""
    global _options_cache, _options_cache_time
    import time
    
    # Return cached version if still valid
    if _options_cache is not None and (time.time() - _options_cache_time) < CACHE_TTL:
        print(f"Using cached options", flush=True)
        return _options_cache
    
    print(f"Loading options from DB (cache miss)... DB={DB_PATH}", flush=True)
    print(f"DB exists: {os.path.exists(DB_PATH)}", flush=True)
    
    try:
        conn = sqlite3.connect(DB_PATH)
        
        # Get all unique action/result pairs
        query = "SELECT DISTINCT action_type, result FROM events WHERE action_type IS NOT NULL"
        df = pd.read_sql_query(query, conn)
        
        # Build dictionary: { "SERVE": ["POINT", "ERROR", "None"], ... }
        options = {}
        for action in df['action_type'].unique():
            # Get results for this action
            results = df[df['action_type'] == action]['result'].unique().tolist()
            # Convert None to string "None" for UI handling
            clean_results = []
            for r in results:
                if r is None:
                    clean_results.append("None")
                else:
                    clean_results.append(str(r))
            
            # Sort for better UI
            clean_results.sort()
            options[action] = clean_results
            
        # Get Seasons from matches table
        seasons_df = pd.read_sql_query("""
            SELECT DISTINCT m.season 
            FROM matches m 
            WHERE m.season IS NOT NULL 
            ORDER BY m.season DESC
        """, conn)
        seasons = seasons_df['season'].tolist()
        
        # Get Teams
        teams_df = pd.read_sql_query("SELECT DISTINCT team_name FROM events WHERE team_name IS NOT NULL ORDER BY team_name", conn)
        teams = teams_df['team_name'].tolist()
        
        # Get Players Mapping: { "TeamName": ["Player1", "Player2"] }
        players_df = pd.read_sql_query("SELECT DISTINCT team_name, player_name FROM events WHERE player_name IS NOT NULL AND team_name IS NOT NULL ORDER BY team_name, player_name", conn)
        
        players_by_team = {}
        all_players_set = set()
        
        for _, row in players_df.iterrows():
            t_name = row['team_name']
            p_name = row['player_name']
            all_players_set.add(p_name)
            
            if t_name not in players_by_team:
                players_by_team[t_name] = []
            players_by_team[t_name].append(p_name)
            
        all_players = sorted(list(all_players_set))
        
        # Get Matches with readable labels - LIMIT for performance
        matches_query = """
            SELECT m.match_url_id as external_id, m.date, m.season, t1.name as home, t2.name as away 
            FROM matches m
            LEFT JOIN teams t1 ON m.home_team_id = t1.team_id
            LEFT JOIN teams t2 ON m.away_team_id = t2.team_id
            WHERE m.status = 'FINISHED'
            ORDER BY m.date DESC
            LIMIT 500
        """
        matches_df = pd.read_sql_query(matches_query, conn)
        matches = []
        for _, row in matches_df.iterrows():
            date_str = str(row['date']).split()[0] # YYYY-MM-DD
            label = f"{date_str}: {row['home']} vs {row['away']}"
            matches.append({
                'id': row['external_id'], 
                'label': label,
                'home': row['home'],
                'away': row['away'],
                'season': row['season']
            })
        
        conn.close()
        
        # Save to cache
        result = (options, teams, all_players, players_by_team, matches, seasons)
        _options_cache = result
        _options_cache_time = time.time()
        
        print(f"Options loaded: {len(options)} action types, {len(teams)} teams, {len(all_players)} players, {len(matches)} matches, {len(seasons)} seasons", flush=True)
        
        return result
    except Exception as e:
        print(f"Error fetching DB options: {e}")
        import traceback
        traceback.print_exc()
        # Fallback
        return {"SERVE": ["POINT", "ERROR"], "ATTACK": ["POINT", "BLOCKED", "ERROR"]}, [], [], {}, [], []

# --- HTML TEMPLATE ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VolleySequence Explorer</title>
    <style>
        * { box-sizing: border-box; }
        :root {
            --bg-color: #0f172a;
            --card-bg: #1e293b;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --accent-color: #3b82f6;
            --accent-hover: #2563eb;
            --border-color: #334155;
            --success-color: #10b981;
            --danger-color: #ef4444;
        }
        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-primary);
            margin: 0;
            padding: 0;
            min-height: 100vh;
        }
        .container {
            width: 100%;
            max-width: none;
            padding: 2rem;
        }
        h1 {
            font-size: 2rem;
            font-weight: 700;
            margin-bottom: 2rem;
            color: var(--text-primary);
            text-align: center;
            letter-spacing: -0.025em;
        }
        .grid {
            display: grid;
            grid-template-columns: 280px 1fr;
            gap: 2rem;
        }
        .card {
            background-color: var(--card-bg);
            border-radius: 1rem;
            padding: 1.5rem;
            border: 1px solid var(--border-color);
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        }
        .step-list {
            display: flex;
            flex-direction: column;
            gap: 1rem;
        }
        .step-item {
            background-color: var(--bg-color);
            padding: 1rem;
            border-radius: 0.5rem;
            border: 1px solid var(--border-color);
            position: relative;
        }
        .step-item h4 {
            margin: 0 0 0.5rem 0;
            font-size: 0.875rem;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        .form-group {
            margin-bottom: 0.5rem;
        }
        label {
            display: block;
            font-size: 0.75rem;
            color: var(--text-secondary);
            margin-bottom: 0.25rem;
        }
        select, input {
            width: 100%;
            background-color: var(--card-bg);
            border: 1px solid var(--border-color);
            color: var(--text-primary);
            padding: 0.5rem;
            border-radius: 0.375rem;
            font-size: 0.875rem;
            box-sizing: border-box; /* Fix width overlap */
        }
        select:focus, input:focus {
            outline: none;
            border-color: var(--accent-color);
            ring: 2px solid var(--accent-color);
        }
        .btn {
            background-color: var(--accent-color);
            color: white;
            border: none;
            padding: 0.75rem 1.5rem;
            border-radius: 0.5rem;
            cursor: pointer;
            font-weight: 600;
            transition: background-color 0.2s;
            width: 100%;
        }
        .btn:hover {
            background-color: var(--accent-hover);
        }
        .btn-secondary {
            background-color: var(--card-bg);
            border: 1px solid var(--border-color);
            margin-top: 1rem;
        }
        .btn-secondary:hover {
            background-color: var(--border-color);
        }
        .remove-step {
            position: absolute;
            top: 0.5rem;
            right: 0.5rem;
            color: var(--danger-color);
            cursor: pointer;
            font-size: 1.25rem;
            line-height: 1;
        }
        
        /* Stats Area */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
            margin-bottom: 2rem;
        }
        .stat-box {
            background-color: var(--bg-color);
            padding: 1.5rem;
            border-radius: 0.5rem;
            text-align: center;
            border: 1px solid var(--border-color);
        }
        .stat-value {
            font-size: 2.5rem;
            font-weight: 700;
            color: var(--accent-color);
        }
        .stat-label {
            font-size: 0.875rem;
            color: var(--text-secondary);
            margin-top: 0.5rem;
        }
        
        /* Chart Bars */
        .bar-chart {
            display: flex;
            flex-direction: column;
            gap: 0.5rem;
        }
        .bar-row {
            display: flex;
            align-items: center;
            gap: 1rem;
        }
        .bar-label {
            width: 150px;
            text-align: right;
            font-size: 0.875rem;
            color: var(--text-secondary);
        }
        .bar-container {
            flex-grow: 1;
            background-color: var(--bg-color);
            height: 1.5rem;
            border-radius: 0.25rem;
            overflow: hidden;
            position: relative;
        }
        .bar-fill {
            height: 100%;
            background-color: var(--accent-color);
            border-radius: 0.25rem;
            width: 0%;
            transition: width 0.5s ease;
        }
        .bar-value {
            position: absolute;
            right: 0.5rem;
            top: 50%;
            transform: translateY(-50%);
            font-size: 0.75rem;
            color: white;
            text-shadow: 0 1px 2px rgba(0,0,0,0.5);
        }

        #mermaidChart {
            margin-top: 2rem;
            background-color: var(--bg-color);
            padding: 1rem;
            border-radius: 0.5rem;
            border: 1px solid var(--border-color);
            min-height: 200px;
            display: flex;
            justify-content: center;
        }
        
        .nav-tab {
            display: flex;
            align-items: center;
            padding: 0.75rem 1rem;
            margin-bottom: 0.5rem;
            border-radius: 0.5rem;
            cursor: pointer;
            text-decoration: none;
            color: var(--text-secondary);
            transition: background-color 0.2s;
        }
        .nav-tab:hover {
            background-color: rgba(59, 130, 246, 0.1);
        }
        .nav-tab.active {
            background-color: var(--accent-color);
            color: white;
        }
        
        .hidden { display: none; }
    </style>
</head>
<body>
    <div style="display: flex; height: 100vh; width: 100%;">
        <!-- Sidebar Navigation -->
        <div style="width: 220px; background-color: var(--card-bg); border-right: 1px solid var(--border-color); padding: 1rem; display: flex; flex-direction: column;">
            <h2 style="margin: 0 0 2rem 0; font-size: 1.25rem;">VolleySequence</h2>
            <nav style="flex: 1;">
                <div class="nav-tab active" onclick="switchTab('builder')" id="tab-builder">
                    <span style="margin-right: 0.5rem;">🔨</span> Sequence Builder
                </div>
                <a href="/dashboard" class="nav-tab" style="text-decoration: none; color: inherit;">
                    <span style="margin-right: 0.5rem;">📊</span> Dashboard
                </a>
                <a href="/stats" class="nav-tab" style="text-decoration: none; color: inherit;">
                    <span style="margin-right: 0.5rem;">🏆</span> Stats
                </a>
            </nav>
        </div>
        
        <!-- Main Content Area -->
        <div style="flex: 1; overflow-y: auto;">
            <div class="container" id="content-builder">
                <h1>Sequence Builder</h1>
        
        <div class="grid">
            <!-- Sidebar: Builder -->
            <div class="card">
                <!-- Saved Sequences Panel -->
                <div style="border-bottom: 1px solid var(--border-color); padding-bottom: 1rem; margin-bottom: 1rem;">
                    <h4 style="margin-top: 0; margin-bottom: 0.5rem; color: var(--text-secondary);">Saved Sequences</h4>
                    <div class="form-group" style="display: flex; gap: 0.5rem; align-items: center;">
                        <select id="savedSequenceSelect" onchange="loadSavedSequence()" style="flex: 1;">
                            <option value="">-- Select Sequence --</option>
                        </select>
                        <button class="btn btn-secondary" onclick="openEditModal()" style="width: auto; padding: 0.5rem; margin-top: 0; font-size: 1rem;" title="Edit sequence">✏️</button>
                        <button class="btn btn-secondary" onclick="deleteSelectedSequence()" style="width: auto; padding: 0.5rem; margin-top: 0; font-size: 1rem;" title="Delete sequence">🗑️</button>
                    </div>
                </div>
                
                <!-- Moved Global Filters to Top -->
                <div style="border-bottom: 1px solid var(--border-color); padding-bottom: 1rem; margin-bottom: 1rem;">
                    <h4 style="margin-top: 0; margin-bottom: 0.5rem; color: var(--text-secondary);">Global Filters</h4>
                    
                    <div class="form-group">
                        <label>Filter by Season</label>
                        <select id="seasonFilter">
                            <option value="Any">Any Season</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label>Filter by Match</label>
                        <select id="matchFilter">
                            <option value="Any">Any Match</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>Filter by Team</label>
                        <select id="teamFilter">
                            <option value="Any">Any Team</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label>Rotation Number (1-6)</label>
                        <select id="rotationFilter">
                            <option value="Any">Any Rotation</option>
                            <option value="1">Rotation 1 (Setter at P1)</option>
                            <option value="2">Rotation 2 (Setter at P6)</option>
                            <option value="3">Rotation 3 (Setter at P5)</option>
                            <option value="4">Rotation 4 (Setter at P4)</option>
                            <option value="5">Rotation 5 (Setter at P3)</option>
                            <option value="6">Rotation 6 (Setter at P2)</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label>Rally Outcome</label>
                        <select id="rallyOutcomeFilter">
                            <option value="Any">Any Outcome</option>
                            <option value="POINT_SCORED:POINT">Point Scored</option>
                            <option value="ATTACK:POINT">Attack Point</option>
                            <option value="BLOCK:ERROR">Block Error</option>
                            <option value="SERVE:ERROR">Serve Error</option>
                            <option value="DIG:ERROR">Dig Error</option>
                            <option value="BLOCK:POINT">Block Point</option>
                            <option value="ATTACK:ERROR">Attack Error</option>
                            <option value="RECEPTION:ERROR">Reception Error</option>
                            <option value="SERVE:POINT">Serve Point</option>
                            <option value="SET:ERROR">Set Error</option>
                        </select>
                    </div>
                    
                    <div class="form-group">
                        <label>Rally Last Event By</label>
                        <select id="rallyLastTeamFilter">
                            <option value="Any">Any Team</option>
                            <option value="SequenceTeam">Sequence Team (team from Step 1)</option>
                            <option value="FilteredTeam">Filtered Team (from Team filter)</option>
                            <option value="Opponent">Opponent (of Sequence Team)</option>
                        </select>
                    </div>
                </div>

                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem;">
                    <h3 style="margin:0;">Sequence Logic</h3>
                    <button class="btn" style="width:auto; padding:0.25rem 0.5rem; font-size:0.75rem;" onclick="resetForm()">Reset</button>
                </div>
                
                <div id="stepList" class="step-list">
                    <!-- Steps will be injected here -->
                </div>
                
                <button class="btn btn-secondary" onclick="addStep()">+ Add Next Step</button>
                <br><br>

                <div style="margin-top: 2rem; display: flex; gap: 0.5rem;">
                     <button class="btn" id="analyzeBtn" onclick="analyzeSequence()" style="flex: 2;">Run Analysis</button>
                     <button class="btn btn-secondary" onclick="openSaveModal()" style="flex: 1; margin-top: 0;">💾 Save</button>
                </div>
            </div>
            
            <!-- Main: Results -->
            <div class="card" id="resultsArea">
                <div id="welcomeMessage" style="text-align:center; padding: 4rem; color: var(--text-secondary);">
                    <h3>No Analysis Yet</h3>
                    <p>Build a sequence on the left and click "Run Analysis" to see results.</p>
                </div>
                
                <div id="loadingMessage" class="hidden" style="text-align:center; padding: 4rem;">
                    <h3>Analyzing...</h3>
                    <p>Scanning events...</p>
                </div>

                <div id="statsContent" class="hidden">
                    <h3 style="margin-top:0;">Analysis Results</h3>
                    
                    <div class="stats-grid">
                        <div class="stat-box">
                            <div class="stat-value" id="totalCount">0</div>
                            <div class="stat-label">Occurrences Found</div>
                        </div>
                        <div class="stat-box">
                            <div class="stat-value" id="winProb">0%</div>
                            <div class="stat-label">Active Team Win %</div>
                        </div>
                    </div>
                    
                    <h4>Next Action (Distribution)</h4>
                    <div class="bar-chart" id="nextActionChart">
                        <!-- Bars injected here -->
                    </div>

                    <h4 style="margin-top: 2rem;">Decision Tree (What happens next?)</h4>
                    <div id="mermaidChart"></div>
                    
                </div>
            </div>
        </div>
    </div>
    
    <!-- Modal: Zapisz Sekwencje -->
    <div id="saveModal" style="display:none; position:fixed; top:0; left:0; right:0; bottom:0; background:rgba(0,0,0,0.8); z-index:1000; display:none; align-items:center; justify-content:center;">
        <div class="card" style="max-width: 400px; width: 90%;">
            <h3 style="margin-top:0;">Save Sequence</h3>
            
            <div class="form-group">
                <label>Sequence Name *</label>
                <input type="text" id="saveSeqName" placeholder="e.g. K1 Point Attack">
            </div>
            
            <div class="form-group">
                <label>Parent Sequence (Optional)</label>
                <select id="saveSeqParent">
                    <option value="">-- Root Level --</option>
                </select>
                <span style="font-size:0.75rem; color:var(--text-secondary);">Creates sub-sequence under parent</span>
            </div>
            
            <div class="form-group">
                <label>Category</label>
                <input type="text" id="saveSeqCategory" placeholder="e.g. Attack, Reception, Serve" list="categoryList">
                <datalist id="categoryList">
                    <option value="Atak">
                    <option value="Przyjecie">
                    <option value="Serwis">
                    <option value="Blok">
                    <option value="Bledy">
                    <option value="Inne">
                </datalist>
            </div>
            
            <div class="form-group" style="display: flex; align-items: center; gap: 0.5rem;">
                <input type="checkbox" id="saveSeqPublic" checked style="width: auto; margin: 0;">
                <label for="saveSeqPublic" style="margin: 0; cursor: pointer;">Public</label>
            </div>
            
            <div class="form-group">
                <label>Dominant Step (track this player)</label>
                <select id="saveSeqDominant">
                    <!-- Will be populated dynamically from steps array -->
                </select>
                <span style="font-size:0.75rem; color:var(--text-secondary);">Which step's player to track in statistics</span>
            </div>
            
            <div class="form-group">
                <label>Rally Won By</label>
                <select id="saveSeqRallyWon">
                    <option value="Any">Any (don't filter)</option>
                    <option value="SequenceTeam">Sequence Team (team from Step 1)</option>
                    <option value="Opponent">Opponent (of Sequence Team)</option>
                </select>
                <span style="font-size:0.75rem; color:var(--text-secondary);">Filter by who won the rally</span>
            </div>
            
            <div style="display:flex; gap:0.5rem; margin-top:1rem;">
                <button class="btn" id="btnSaveNew" onclick="saveCurrentSequence()" style="flex:1;">Save as New</button>
                <button class="btn" id="btnUpdate" onclick="updateSelectedSequence()" style="flex:1; display:none;">Update</button>
                <button class="btn btn-secondary" onclick="closeSaveModal()" style="flex:1; margin-top:0;">Cancel</button>
            </div>
        </div>
    </div>

    <!-- Import Mermaid via ESM -->
    <script type="module">
        import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
        mermaid.initialize({ startOnLoad: false, theme: 'dark' });
        window.mermaid = mermaid; // Make global
        console.log("Mermaid initialized"); 
    </script>

    <script>
        // Global variables for scope accessibility
        let steps = [];
        let DB_OPTIONS = {};
        let ALL_TEAMS = [];
        let ALL_PLAYERS = [];
        let PLAYERS_BY_TEAM = {};
        let ALL_MATCHES = [];
        let ALL_SEASONS = [];

        try {
            // Inject Python dictionary into JS
            DB_OPTIONS = {{ valid_options | tojson }};
            ALL_TEAMS = {{ teams | tojson }};
            ALL_PLAYERS = {{ players | tojson }};
            PLAYERS_BY_TEAM = {{ players_by_team | tojson }};
            ALL_MATCHES = {{ matches | tojson }};
            ALL_SEASONS = {{ seasons | tojson }};
            
            console.log("DB_OPTIONS loaded:", DB_OPTIONS);
            console.log("Seasons loaded:", ALL_SEASONS);
            
            // Populate Season Dropdown
            const seasonSelect = document.getElementById('seasonFilter');
            ALL_SEASONS.forEach(s => {
                const opt = document.createElement('option');
                opt.value = s;
                opt.innerText = s;
                seasonSelect.appendChild(opt);
            });
            
            // Populate Team Dropdown
            const teamSelect = document.getElementById('teamFilter');
            const matchSelect = document.getElementById('matchFilter');
            
            function populateTeams(matchId) {
                // Clear existing (keep Any)
                teamSelect.innerHTML = '<option value="Any">Any Team</option>';
                
                let teamsToShow = ALL_TEAMS;
                
                // If match selected, filter teams and add "Both Teams" option
                if (matchId !== 'Any') {
                    const matchObj = ALL_MATCHES.find(m => m.id == matchId);
                    if (matchObj) {
                        // Add "Both Teams" option first
                        const bothOpt = document.createElement('option');
                        bothOpt.value = 'BothTeams';
                        bothOpt.innerText = 'Both Teams';
                        teamSelect.appendChild(bothOpt);
                        
                        teamsToShow = [matchObj.home, matchObj.away];
                    }
                }
                
                teamsToShow.forEach(t => {
                    const opt = document.createElement('option');
                    opt.value = t;
                    opt.innerText = t;
                    teamSelect.appendChild(opt);
                });
            }

            
            // Function to populate matches filtered by season
            function populateMatches(selectedSeason) {
                console.log('populateMatches called with season:', selectedSeason);
                matchSelect.innerHTML = '<option value="Any">Any Match</option>';
                
                let matchesToShow = ALL_MATCHES;
                
                // Filter by season if not "Any"
                if (selectedSeason && selectedSeason !== 'Any') {
                    matchesToShow = ALL_MATCHES.filter(m => m.season === selectedSeason);
                    console.log('Filtered matches count:', matchesToShow.length);
                }
                
                matchesToShow.forEach(m => {
                    const opt = document.createElement('option');
                    opt.value = m.id; // external_id
                    opt.innerText = m.label;
                    matchSelect.appendChild(opt);
                });
                
                // Reset team filter when match list changes
                populateTeams('Any');
            }
            
            // Populate Match Dropdown (initial - all matches)
            populateMatches('Any');
            
            // Season filter listener
            console.log('Adding season listener to:', seasonSelect);
            seasonSelect.addEventListener('change', (e) => {
                console.log('Season changed to:', e.target.value);
                populateMatches(e.target.value);
            });
            
            // Initial population
            populateTeams('Any');
            
            // Listeners
            matchSelect.addEventListener('change', (e) => {
                populateTeams(e.target.value);
            });
            
            teamSelect.addEventListener('change', (e) => {
                // Re-render steps to update player dropdowns based on new team filter
                if (typeof renderSteps === 'function') renderSteps();
            });

            // Functions inside try mostly for organization, but accessing globals
            function renderSteps() {
                const list = document.getElementById('stepList');
                list.innerHTML = '';
                
                steps.forEach((step, index) => {
                    const el = document.createElement('div');
                    el.className = 'step-item';
                    
                    // Build Action Options
                    const keys = Object.keys(DB_OPTIONS).sort();
                    const actionOptions = keys.map(act => 
                        `<option value="${act}" ${step.action_type === act ? 'selected' : ''}>${act}</option>`
                    ).join('');
                    
                    // Build Result Options based on current action_type
                    const validResults = DB_OPTIONS[step.action_type] || [];
                    const stepResult = step.result || 'Any';
                    const resultOptions = [`<option value="Any" ${stepResult==='Any'?'selected':''}>Any</option>`]
                        .concat(validResults.map(res => 
                            `<option value="${res}" ${stepResult === res ? 'selected' : ''}>${res}</option>`
                        )).join('');
                    
                    // Build Player Options for this step - filtered by global Team filter
                    const selectedTeam = document.getElementById('teamFilter').value;
                    let playersToShow = ALL_PLAYERS;
                    if (selectedTeam && selectedTeam !== 'Any') {
                        if (selectedTeam === 'BothTeams') {
                            // Get both teams from selected match
                            const matchId = document.getElementById('matchFilter').value;
                            const matchObj = ALL_MATCHES.find(m => m.id == matchId);
                            if (matchObj) {
                                const homePlayers = PLAYERS_BY_TEAM[matchObj.home] || [];
                                const awayPlayers = PLAYERS_BY_TEAM[matchObj.away] || [];
                                playersToShow = [...new Set([...homePlayers, ...awayPlayers])].sort();
                            }
                        } else {
                            playersToShow = PLAYERS_BY_TEAM[selectedTeam] || [];
                        }
                    }
                    const playerOptions = [`<option value="Any" ${!step.player || step.player==='Any'?'selected':''}>Any Player</option>`]
                        .concat(playersToShow.map(p => 
                            `<option value="${p}" ${step.player === p ? 'selected' : ''}">${p}</option>`
                        )).join('');

                    el.innerHTML = `
                        <span class="remove-step" onclick="removeStep(${index})">X</span>
                        <h4>Step ${index + 1}</h4>
                        
                        <div class="form-group">
                            <label>Action Type</label>
                            <select onchange="updateStep(${index}, 'action_type', this.value)">
                                ${actionOptions}
                            </select>
                        </div>
                        
                        <div class="form-group">
                            <label>Result</label>
                            <select onchange="updateStep(${index}, 'result', this.value)">
                                ${resultOptions}
                            </select>
                        </div>
                        
                        <div class="form-group">
                            <label>Player (optional)</label>
                            <select onchange="updateStep(${index}, 'player', this.value)">
                                ${playerOptions}
                            </select>
                        </div>
                        
                        <div class="form-group">
                            <label>Player Position</label>
                            <select onchange="updateStep(${index}, 'player_position', this.value)">
                                <option value="Any" ${!step.player_position || step.player_position==='Any'?'selected':''}>Any Position</option>
                                <option value="P1" ${step.player_position==='P1'?'selected':''}>P1 (Right Back)</option>
                                <option value="P2" ${step.player_position==='P2'?'selected':''}>P2 (Right Front)</option>
                                <option value="P3" ${step.player_position==='P3'?'selected':''}>P3 (Middle Front)</option>
                                <option value="P4" ${step.player_position==='P4'?'selected':''}>P4 (Left Front)</option>
                                <option value="P5" ${step.player_position==='P5'?'selected':''}>P5 (Left Back)</option>
                                <option value="P6" ${step.player_position==='P6'?'selected':''}>P6 (Middle Back)</option>
                            </select>
                        </div>
                        
                        ${index > 0 ? `
                            <div class="form-group">
                                <label>Team Relative To Previous</label>
                                <select onchange="updateStep(${index}, 'team', this.value)">
                                    <option value="same" ${step.team==='same'?'selected':''}>Same Team</option>
                                    <option value="opponent" ${step.team==='opponent'?'selected':''}>Opponent</option>
                                </select>
                            </div>
                        ` : ''}
                    `;
                    list.appendChild(el);
                });
            }

            // Define functions globally accessible
            window.renderSteps = renderSteps; 
            
            function addStep() {
                const keys = Object.keys(DB_OPTIONS).sort();
                if (keys.length === 0) {
                    alert("No actions found in database!");
                    return;
                }
                const defaultAction = keys[0];
                steps.push({
                    action_type: defaultAction,
                    result: 'Any',
                    player: 'Any',
                    player_position: 'Any',
                    team: steps.length === 0 ? 'any' : 'same'
                });
                renderSteps();
            }
            window.addStep = addStep;

            function removeStep(index) {
                steps.splice(index, 1);
                renderSteps();
            }
            window.removeStep = removeStep;
            
            function updateStep(index, field, value) {
                steps[index][field] = value;
                // If action changed, reset result to Any because old result might be invalid
                if (field === 'action_type') {
                    steps[index]['result'] = 'Any';
                    renderSteps(); // Re-render to update result options
                }
            }
            window.updateStep = updateStep;
            
            function resetForm() {
                steps = [];
                addStep();
            }
            window.resetForm = resetForm;

            // Init
            addStep();
            
        } catch (e) {
            console.error("Initialization Error:", e);
            alert("Startup Error: " + e.message + "\\nCheck console for details.");
        }

        // Define analyzeSequence globally
        window.analyzeSequence = async function() {
            if (steps.length === 0) { alert("Add at least one step."); return; }
            
            document.getElementById('welcomeMessage').classList.add('hidden');
            document.getElementById('statsContent').classList.add('hidden');
            document.getElementById('loadingMessage').classList.remove('hidden');
            
            try {
                // Gather filters
                const seasonVal = document.getElementById('seasonFilter').value;
                const teamVal = document.getElementById('teamFilter').value;
                const matchVal = document.getElementById('matchFilter').value;
                const rotationVal = document.getElementById('rotationFilter').value;
                const rallyOutcomeVal = document.getElementById('rallyOutcomeFilter').value;
                const rallyLastTeamVal = document.getElementById('rallyLastTeamFilter').value;
                
                const payload = {
                    steps: steps,
                    filters: {
                        season: seasonVal,
                        team_name: teamVal,
                        match_id: matchVal,
                        rotation_number: rotationVal,
                        rally_outcome: rallyOutcomeVal,
                        rally_last_team: rallyLastTeamVal
                    }
                };

                const response = await fetch('/analyze', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                
                const data = await response.json();
                
                document.getElementById('loadingMessage').classList.add('hidden');
                document.getElementById('statsContent').classList.remove('hidden');
                
                renderStats(data);
                
            } catch (err) {
                console.error(err);
                alert("Error running analysis: " + err);
                document.getElementById('loadingMessage').classList.add('hidden');
            }
        }
        
        function renderStats(data) {
            document.getElementById('totalCount').innerText = data.count;
            
            // Win %
            const winP = data.win_prob ? (data.win_prob.wins / (data.win_prob.wins + data.win_prob.losses) * 100).toFixed(1) : 0;
            document.getElementById('winProb').innerText = winP + "%";
            document.getElementById('winProb').style.color = winP > 50 ? '#10b981' : (winP < 40 ? '#ef4444' : '#f8fafc');
            
            // Charts
            renderBarChart('nextActionChart', data.detailed_next);
            
            // Render Mermaid flow
            renderMermaidFlow(data.detailed_next, data.count);
        }
        
        async function renderMermaidFlow(detailedData, totalCount) {
             const container = document.getElementById('mermaidChart');
             container.innerHTML = 'Rendering tree...';
             
             if (!detailedData || detailedData.length === 0) {
                 container.innerHTML = 'No next events.';
                 return;
             }
             
             // Aggregate data for graph
             const actionNodeMap = {}; // Action -> Count
             const resultMap = {}; // Action -> Result -> Count
             
             detailedData.forEach(item => {
                 actionNodeMap[item.action] = (actionNodeMap[item.action] || 0) + item.count;
                 if (!resultMap[item.action]) resultMap[item.action] = {};
                 resultMap[item.action][item.result] = (resultMap[item.action][item.result] || 0) + item.count;
             });
             
             // Build Graph definition
             let graph = "graph TD\\n";
             graph += "  START[Analyzed Sequence]:::startClass\\n";
             graph += "  classDef startClass fill:#3b82f6,color:white,stroke:#1e293b;\\n";
             graph += "  classDef actionClass fill:#1e293b,color:#f8fafc,stroke:#3b82f6;\\n";
             graph += "  classDef resultClass fill:#0f172a,color:#94a3b8,stroke:#334155;\\n";
             
             // Sort and take top 7 actions to avoid clutter
             const topActions = Object.entries(actionNodeMap)
                .sort((a,b) => b[1] - a[1])
                .slice(0, 7);
                
             topActions.forEach(([act, count], idx) => {
                 const pct = Math.round(count / totalCount * 100);
                 const nodeId = `ACT_${idx}`;
                 // Escape label (quote it for safety)
                 const label = `${act} (${pct}%)`;
                 graph += `  START -->|${count}| ${nodeId}["${label}"]:::actionClass\\n`;
                 
                 // Add Results for this action
                 const results = resultMap[act];
                 const topResults = Object.entries(results)
                    .sort((a,b) => b[1] - a[1]);
                    // No slice - show ALL results
                 
                 topResults.forEach(([res, rCount], rIdx) => {
                     const rPct = Math.round(rCount / count * 100);
                     const rNodeId = `RES_${idx}_${rIdx}`;
                     // NEW: Add count to label
                     const rLabel = `${res} <br/>(n=${rCount}, ${rPct}%)`;
                     graph += `  ${nodeId} --> ${rNodeId}["${rLabel}"]:::resultClass\\n`;
                 });
             });
             
             console.log("Mermaid Graph:\\n", graph);

             // Render
             try {
                if (window.mermaid) {
                    const { svg } = await window.mermaid.render('mermaidSvg', graph);
                    container.innerHTML = svg;
                } else {
                    container.innerHTML = "Mermaid library not loaded.";
                }
             } catch(e) {
                 console.error(e);
                 container.innerHTML = "Error rendering graph.";
             }
        }
        
        function renderBarChart(elementId, items) {
             const container = document.getElementById(elementId);
             container.innerHTML = '';
             
             if (!items || items.length === 0) {
                 container.innerHTML = '<div style="text-align:center; color:#666;">No data</div>';
                 return;
             }
             
             // Find max for bar scaling, total for percentages
             const maxVal = Math.max(...items.map(i => i.count));
             const totalVal = items.reduce((sum, i) => sum + i.count, 0);
             
             items.slice(0, 8).forEach(item => { // Top 8
                 const barWidth = (item.count / maxVal * 100); // For visual bar width
                 const pct = (item.count / totalVal * 100); // For percentage display
                 const row = document.createElement('div');
                 row.className = 'bar-row';
                 row.innerHTML = `
                    <div class="bar-label">${item.action}: ${item.result}</div>
                    <div class="bar-container">
                        <div class="bar-fill" style="width: ${barWidth}%"></div>
                        <span class="bar-value">${item.count} (${pct.toFixed(1)}%)</span>
                    </div>
                 `;
                 container.appendChild(row);
             });
         }
         
        // === SAVED SEQUENCES FUNCTIONS ===
        let SAVED_SEQUENCES = [];
        
        // Load sequences from DB on page load
        async function loadSequencesFromDB() {
            try {
                const response = await fetch('/sequences');
                SAVED_SEQUENCES = await response.json();
                populateSavedSequencesDropdown();
            } catch (err) {
                console.error('Error loading sequences:', err);
            }
        }
        // Reusable function to render options with hierarchy and colors
        function renderHierarchicalOptions(sequences, selectElement) {
            // Dark theme compatible colors (Slate palette)
            const levelColors = [
                '#0f172a',  // Level 0 - Slate 900 (Deepest dark)
                '#1e293b',  // Level 1 - Slate 800
                '#334155',  // Level 2 - Slate 700
                '#475569',  // Level 3 - Slate 600
                '#64748b',  // Level 4 - Slate 500
                '#94a3b8',  // Level 5 - Slate 400
            ];
            
            const seqMap = {};
            sequences.forEach(s => seqMap[s.id] = s);
            
            const roots = sequences.filter(s => !s.parent_id || !seqMap[s.parent_id]);
            
            function addWithChildren(seq, depth) {
                const indent = '\u00A0\u00A0'.repeat(depth);
                const prefix = depth > 0 ? '-- ' : '';
                const color = levelColors[Math.min(depth, levelColors.length - 1)];
                
                const opt = document.createElement('option');
                opt.value = seq.id;
                opt.textContent = indent + prefix + seq.name;
                opt.style.backgroundColor = color;
                opt.style.color = '#f8fafc';
                selectElement.appendChild(opt);
                
                const children = sequences.filter(s => s.parent_id === seq.id);
                children.forEach(child => addWithChildren(child, depth + 1));
            }
            
            roots.forEach(seq => addWithChildren(seq, 0));
        }

        function populateSavedSequencesDropdown() {
            const select = document.getElementById('savedSequenceSelect');
            select.innerHTML = '<option value="">-- Select Sequence --</option>';
            renderHierarchicalOptions(SAVED_SEQUENCES, select);
        }
        
        function loadSavedSequence() {
            const select = document.getElementById('savedSequenceSelect');
            const seqId = select.value;
            if (!seqId) return;
            
            const seq = SAVED_SEQUENCES.find(s => s.id == seqId);
            if (!seq) return;
            
            // Load steps into builder
            steps = seq.steps.map(s => ({...s})); // Clone
            renderSteps();
            
            console.log('Loaded sequence:', seq.name);
        }
        
        async function openSaveModal() {
            if (steps.length === 0) {
                alert('Dodaj przynajmniej jeden krok sekwencji.');
                return;
            }
            
            // Reset edit mode - this is a new save
            editingSequenceId = null;
            document.getElementById('btnSaveNew').style.display = 'block';
            document.getElementById('btnUpdate').style.display = 'none';
            
            document.getElementById('saveModal').style.display = 'flex';
            document.getElementById('saveSeqName').value = '';
            document.getElementById('saveSeqCategory').value = '';
            document.getElementById('saveSeqPublic').checked = true;
            document.getElementById('saveSeqRallyWon').value = 'Any';
            
            // Populate dominant step dropdown based on current steps
            const dominantSelect = document.getElementById('saveSeqDominant');
            dominantSelect.innerHTML = '';
            steps.forEach((step, idx) => {
                const opt = document.createElement('option');
                opt.value = idx;
                opt.textContent = `Step ${idx + 1}: ${step.action_type}`;
                dominantSelect.appendChild(opt);
            });
            
            // Populate parent dropdown
            const parentSelect = document.getElementById('saveSeqParent');
            parentSelect.innerHTML = '<option value="">-- Root Level --</option>';
            
            try {
                const response = await fetch('/sequences');
                const sequences = await response.json();
                renderHierarchicalOptions(sequences, parentSelect);
            } catch (err) {
                console.error('Error loading sequences for parent dropdown:', err);
            }
        }
        
        function closeSaveModal() {
            document.getElementById('saveModal').style.display = 'none';
        }
        
        async function saveCurrentSequence() {
            const name = document.getElementById('saveSeqName').value.trim();
            const category = document.getElementById('saveSeqCategory').value.trim() || 'Other';
            const isPublic = document.getElementById('saveSeqPublic').checked;
            const parentId = document.getElementById('saveSeqParent').value;
            const dominantStepIndex = parseInt(document.getElementById('saveSeqDominant').value) || 0;
            const rallyWonBy = document.getElementById('saveSeqRallyWon').value || 'Any';
            
            if (!name) {
                alert('Please enter a sequence name.');
                return;
            }
            
            const payload = {
                name: name,
                category: category,
                steps: steps,
                is_public: isPublic,
                dominant_step_index: dominantStepIndex,
                rally_won_by: rallyWonBy
            };
            
            // Add parent_id if selected
            if (parentId) {
                payload.parent_id = parseInt(parentId);
            }
            
            try {
                const response = await fetch('/sequences', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    alert('Sequence saved!');
                    closeSaveModal();
                    loadSequencesFromDB(); // Refresh dropdown
                } else {
                    alert('Error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                alert('Connection error: ' + err);
            }
        }
        
        async function deleteSelectedSequence() {
            const select = document.getElementById('savedSequenceSelect');
            const seqId = select.value;
            
            if (!seqId) {
                alert('First select a sequence to delete.');
                return;
            }
            
            const seq = SAVED_SEQUENCES.find(s => s.id == seqId);
            if (!seq) return;
            
            if (!confirm(`Are you sure you want to delete sequence "${seq.name}"?`)) {
                return;
            }
            
            try {
                const response = await fetch(`/sequences/${seqId}`, {
                    method: 'DELETE'
                });
                
                if (response.ok) {
                    alert('Sequence deleted!');
                    select.value = '';
                    loadSequencesFromDB(); // Refresh dropdown
                } else {
                    const data = await response.json();
                    alert('Error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                alert('Connection error: ' + err);
            }
        }
        
        // Current editing sequence ID (null if creating new)
        let editingSequenceId = null;
        
        async function openEditModal() {
            const select = document.getElementById('savedSequenceSelect');
            const seqId = select.value;
            
            if (!seqId) {
                alert('First select a sequence to edit.');
                return;
            }
            
            const seq = SAVED_SEQUENCES.find(s => s.id == seqId);
            if (!seq) return;
            
            // Load steps into builder
            steps = seq.steps.map(s => ({...s}));
            renderSteps();
            
            // Store editing ID
            editingSequenceId = seq.id;
            
            // Show Update button, hide Save New
            document.getElementById('btnSaveNew').style.display = 'none';
            document.getElementById('btnUpdate').style.display = 'block';
            
            // Open save modal with pre-filled data
            document.getElementById('saveModal').style.display = 'flex';
            document.getElementById('saveSeqName').value = seq.name;
            document.getElementById('saveSeqCategory').value = seq.category || '';
            document.getElementById('saveSeqPublic').checked = seq.is_public !== false;
            
            // Populate dominant step dropdown
            const dominantSelect = document.getElementById('saveSeqDominant');
            dominantSelect.innerHTML = '';
            steps.forEach((step, idx) => {
                const opt = document.createElement('option');
                opt.value = idx;
                opt.textContent = `Step ${idx + 1}: ${step.action_type}`;
                if (idx === (seq.dominant_step_index || 0)) opt.selected = true;
                dominantSelect.appendChild(opt);
            });
            
            // Set rally won by
            document.getElementById('saveSeqRallyWon').value = seq.rally_won_by || 'Any';
            
            // Populate parent dropdown
            const parentSelect = document.getElementById('saveSeqParent');
            parentSelect.innerHTML = '<option value="">-- Root Level --</option>';
            
            try {
                const response = await fetch('/sequences');
                const sequences = await response.json();
                // Filter out self to avoid circular reference
                const filteredSeqs = sequences.filter(s => s.id !== seq.id);
                renderHierarchicalOptions(filteredSeqs, parentSelect);
                if (seq.parent_id) parentSelect.value = seq.parent_id;
            } catch (err) {
                console.error('Error loading sequences for parent dropdown:', err);
            }
        }
        
        async function updateSelectedSequence() {
            if (!editingSequenceId) {
                // Fallback to create new
                await saveCurrentSequence();
                return;
            }
            
            const name = document.getElementById('saveSeqName').value.trim();
            const category = document.getElementById('saveSeqCategory').value.trim() || 'Other';
            const isPublic = document.getElementById('saveSeqPublic').checked;
            const parentId = document.getElementById('saveSeqParent').value;
            const dominantStepIndex = parseInt(document.getElementById('saveSeqDominant').value) || 0;
            const rallyWonBy = document.getElementById('saveSeqRallyWon').value || 'Any';
            
            if (!name) {
                alert('Please enter a sequence name.');
                return;
            }
            
            const payload = {
                name: name,
                category: category,
                steps: steps,
                is_public: isPublic,
                dominant_step_index: dominantStepIndex,
                rally_won_by: rallyWonBy
            };
            
            if (parentId) {
                payload.parent_id = parseInt(parentId);
            }
            
            try {
                const response = await fetch(`/sequences/${editingSequenceId}`, {
                    method: 'PUT',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                
                const data = await response.json();
                
                if (response.ok) {
                    alert('Sequence updated!');
                    closeSaveModal();
                    editingSequenceId = null;
                    loadSequencesFromDB();
                } else {
                    alert('Error: ' + (data.error || 'Unknown error'));
                }
            } catch (err) {
                alert('Connection error: ' + err);
            }
        }
        
        // Load sequences on page load
        loadSequencesFromDB();

    </script>
    
    <!-- Tab Switching Script -->
    <script>
        // Dashboard data loading function (must be defined before switchTab uses it)
        async function loadDashboardData() {
            // Read ALL Global Filters from Sequence Builder
            const season = document.getElementById('seasonFilter')?.value || '';
            const team = document.getElementById('teamFilter')?.value || '';
            const match = document.getElementById('matchFilter')?.value || '';
            const rotation = document.getElementById('rotationFilter')?.value || '';
            const rallyOutcome = document.getElementById('rallyOutcomeFilter')?.value || '';
            const rallyLastTeam = document.getElementById('rallyLastTeamFilter')?.value || '';
            
            // Build query params
            const params = new URLSearchParams();
            if (season && season !== 'Any') params.append('season', season);
            if (team && team !== 'Any') params.append('team', team);
            if (match && match !== 'Any') params.append('match_id', match);
            if (rotation && rotation !== 'Any') params.append('rotation', rotation);
            if (rallyOutcome && rallyOutcome !== 'Any') params.append('rally_outcome', rallyOutcome);
            if (rallyLastTeam && rallyLastTeam !== 'Any') params.append('rally_last_team', rallyLastTeam);
            
            const url = '/dashboard/all' + (params.toString() ? '?' + params.toString() : '');
            
            try {
                const response = await fetch(url);
                const data = await response.json();
                
                // Directly render dashboard (no event system)
                renderDashboard(data);
            } catch (err) {
                console.error('Error loading dashboard data:', err);
            }
        }
        
        // Dashboard rendering function
        function renderDashboard(data) {
            if (!data || !data.sequences) return;
            
            document.getElementById('dash-loadingText').style.display = 'none';
            const container = document.getElementById('dash-categoriesContainer');
            container.innerHTML = '';
            container.style.display = 'grid';
            container.style.gridTemplateColumns = 'repeat(auto-fit, minmax(300px, 1fr))';
            container.style.gap = '1rem';
            
            // Category colors
            const CATEGORY_COLORS = {
                'Attack': '#ef4444', 'Atak': '#ef4444',
                'Reception': '#10b981', 'Przyjecie': '#10b981',
                'Serve': '#f59e0b', 'Serwis': '#f59e0b',
                'Block': '#8b5cf6', 'Blok': '#8b5cf6',
                'Errors': '#ef4444', 'Bledy': '#ef4444',
                'Other': '#3b82f6', 'Inne': '#3b82f6'
            };
            
            const getCategoryColor = (cat) => CATEGORY_COLORS[cat] || '#3b82f6';
            
            // Group by category
            const byCategory = {};
            data.sequences.forEach(seq => {
                if (!byCategory[seq.category]) byCategory[seq.category] = [];
                byCategory[seq.category].push(seq);
            });
            
            // Render each category
            Object.keys(byCategory).forEach(cat => {
                const section = document.createElement('div');
                section.style.background = 'var(--bg-color)';
                section.style.padding = '1rem';
                section.style.borderRadius = '8px';
                const color = getCategoryColor(cat);
                
                let html = `<h4 style="color: ${color}; margin: 0 0 0.75rem 0; border-left: 4px solid ${color}; padding-left: 0.5rem;">${cat}</h4>`;
                html += '<table style="margin-bottom: 0;"><tbody>';
                
                // Build hierarchy - recursive approach
                const categorySeqs = byCategory[cat];
                const allSeqs = data.sequences; // Need all sequences for cross-category parents
                
                // Recursive function to render a sequence and its children
                function renderSeqWithChildren(seq, depth) {
                    const indent = depth * 1.5; // 1.5rem per level
                    const prefix = depth > 0 ? '"s" ' : '';
                    
                    html += `<tr onclick="window.loadDashPlayerStats && window.loadDashPlayerStats(${seq.id})" style="cursor:pointer;" class="seq-row">
                        <td style="padding: 0.5rem; padding-left: ${indent + 0.5}rem;">${prefix}${seq.name}</td>
                        <td class="count-cell" style="text-align:right; padding: 0.5rem; color: ${color};">${seq.occurrences.toLocaleString()}</td>
                    </tr>`;
                    
                    // Find children of this sequence (from ALL sequences, not just this category)
                    const children = allSeqs.filter(s => s.parent_id === seq.id);
                    children.forEach(child => {
                        renderSeqWithChildren(child, depth + 1);
                    });
                }
                
                // Start with root sequences (no parent) in this category
                const roots = categorySeqs.filter(s => !s.parent_id);
                roots.forEach(seq => renderSeqWithChildren(seq, 0));
                
                html += '</tbody></table>';
                section.innerHTML = html;
                container.appendChild(section);
            });
            
            // Render chart
            if (document.getElementById('dash-barChart')) {
                const ctx = document.getElementById('dash-barChart').getContext('2d');
                // Destroy existing chart if any
                if (window.dashChart) window.dashChart.destroy();
                
                window.dashChart = new Chart(ctx, {
                    type: 'bar',
                    data: {
                        labels: data.sequences.map(s => s.name),
                        datasets: [{
                            label: 'Occurrences',
                            data: data.sequences.map(s => s.occurrences),
                            backgroundColor: data.sequences.map(s => getCategoryColor(s.category))
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        indexAxis: 'y',
                        plugins: { legend: { display: false } },
                        scales: { y: { beginAtZero: true } }
                    }
                });
            }
        }
        
        async function loadDashPlayerStats(seqId) {
            const seq = DASH_SEQUENCES.find(s => s.id === seqId);
            if (!seq) return;
            
            document.getElementById('dash-playerStatsCard').style.display = 'block';
            document.getElementById('dash-playerStatsTitle').innerText = `Players: ${seq.name}`;
            
            const response = await fetch('/dashboard/players/' + seqId);
            const players = await response.json();
            
            const tbody = document.getElementById('dash-playersTableBody');
            tbody.innerHTML = '';
            
            players.forEach((p, index) => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td style="color:var(--text-secondary);">${index + 1}</td>
                    <td>${p.player}</td>
                    <td class="count-cell" style="text-align:right;">${p.occurrences.toLocaleString()}</td>
                `;
                tbody.appendChild(tr);
            });
            
            document.getElementById('dash-playerStatsCard').scrollIntoView({ behavior: 'smooth' });
        }
    </script>
    <script>
        // Refresh cache function for Dashboard
        async function refreshDashCache() {
            const btn = event.target;
            btn.disabled = true;
            btn.innerText = 'Refreshing...';
            
            try {
                await fetch('/dashboard/refresh', { method: 'POST' });
                btn.innerText = '🔄 Refresh Cache';
                btn.disabled = false;
                
                // Reload dashboard
                window.dashboardLoaded = false;
                loadDashboardData();
            } catch (err) {
                console.error('Error refreshing cache:', err);
                btn.innerText = '🔄 Refresh Cache';
                btn.disabled = false;
            }
        }
        
        function switchTab(tabName) {
            // Hide all content (with null checks)
            const contentBuilder = document.getElementById('content-builder');
            const contentDashboard = document.getElementById('content-dashboard');
            const contentStats = document.getElementById('content-stats');
            
            if (contentBuilder) contentBuilder.style.display = 'none';
            if (contentDashboard) contentDashboard.style.display = 'none';
            if (contentStats) contentStats.style.display = 'none';
            
            // Remove active class from all tabs
            document.getElementById('tab-builder')?.classList.remove('active');
            document.getElementById('tab-dashboard')?.classList.remove('active');
            document.getElementById('tab-stats')?.classList.remove('active');
            
            // Show selected content and activate tab
            const targetContent = document.getElementById('content-' + tabName);
            const targetTab = document.getElementById('tab-' + tabName);
            if (targetContent) targetContent.style.display = 'block';
            if (targetTab) targetTab.classList.add('active');
            
            // Load dashboard data if switching to dashboard
            if (tabName === 'dashboard' && !window.dashboardLoaded) {
                loadDashboardData();
                window.dashboardLoaded = true;
            }
            
            // Load stats data if switching to stats
            if (tabName === 'stats' && !window.statsLoaded) {
                if (typeof window.loadStatsData === 'function') {
                    window.loadStatsData();
                }
                window.statsLoaded = true;
            }
        }
    </script>
            </div>
            
        </div>
    </div>
</body>
</html>
"""

# --- STATS PAGE TEMPLATE ---
STATS_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Player Stats - VolleySequence</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * { box-sizing: border-box; }
        :root {
            --bg-color: #0f172a;
            --card-bg: #1e293b;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
            --border-color: #334155;
            --accent: #3b82f6;
        }
        body { 
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: var(--bg-color); 
            color: var(--text-primary); 
            margin: 0; 
            padding: 0;
            min-height: 100vh;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
        .header h1 { margin: 0; }
        .back-link { color: var(--accent); text-decoration: none; }
        .back-link:hover { text-decoration: underline; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1rem; }
        .card { 
            background: var(--card-bg); 
            border-radius: 8px; 
            padding: 1.5rem; 
            border: 1px solid var(--border-color);
        }
        .seq-box { 
            background: var(--bg-color); 
            padding: 0.75rem; 
            border-radius: 6px; 
            margin-bottom: 0.75rem;
        }
        .seq-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
        table { width: 100%; border-collapse: collapse; font-size: 0.875rem; }
        td { padding: 0.25rem 0.5rem; }
        .loading { color: var(--text-secondary); }
        .sidebar { width: 220px; background: var(--card-bg); border-right: 1px solid var(--border-color); padding: 1rem; display: flex; flex-direction: column; }
        .nav-tab { padding: 0.75rem 1rem; border-radius: 6px; cursor: pointer; margin-bottom: 0.25rem; display: block; text-decoration: none; color: inherit; }
        .nav-tab:hover { background: var(--bg-color); }
        .nav-tab.active { background: var(--accent); color: white; }
        .main-layout { display: flex; height: 100vh; width: 100%; }
        .content-area { flex: 1; overflow-y: auto; padding: 2rem; }
        
        /* Internal Tabs */
        .stats-tabs {
            display: flex;
            gap: 2rem;
            border-bottom: 1px solid var(--border-color);
            margin-bottom: 1.5rem;
        }
        .stats-tab {
            padding: 0.75rem 0;
            cursor: pointer;
            color: var(--text-secondary);
            border-bottom: 2px solid transparent;
            transition: all 0.2s;
            font-weight: 500;
            letter-spacing: 0.05em;
        }
        .stats-tab:hover {
            color: var(--text-primary);
        }
        .stats-tab.active {
            color: var(--text-primary);
            border-bottom-color: var(--accent);
        }
        .tab-content { display: none; }
        .tab-content.active { display: block; }

        /* Custom Multi-Select Styles */
        .multi-select-container {
            position: relative;
            min-width: 300px;
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 6px;
            color: var(--text-primary);
            font-family: inherit;
        }
        .multi-select-header {
            padding: 0.5rem 0.75rem;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            user-select: none;
            min-height: 2.5rem;
        }
        .multi-select-header:hover {
            background: rgba(255, 255, 255, 0.05);
        }
        .multi-select-options {
            display: none;
            position: absolute;
            top: 100%;
            left: -1px;
            width: calc(100% + 2px);
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-top: none;
            border-radius: 0 0 6px 6px;
            max-height: 300px;
            overflow-y: auto;
            z-index: 1000;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.5);
        }
        .multi-select-options.open {
            display: block;
        }
        .multi-select-option {
            padding: 0.5rem 0.75rem;
            display: flex;
            align-items: center;
            gap: 0.75rem;
            cursor: pointer;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            transition: background 0.2s;
        }
        .multi-select-option:last-child {
            border-bottom: none;
        }
        .multi-select-option:hover {
            background: rgba(59, 130, 246, 0.1);
        }
        .multi-select-option input[type="checkbox"] {
            accent-color: var(--accent);
            width: 16px;
            height: 16px;
            cursor: pointer;
        }
        .multi-select-option label {
            flex: 1;
            cursor: pointer;
            display: block;
            line-height: 1.4;
        }
        .ms-count-badge {
            background: var(--accent);
            color: white;
            font-size: 0.75rem;
            padding: 2px 8px;
            border-radius: 12px;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class="main-layout">
        <!-- Sidebar -->
        <div class="sidebar">
            <h2 style="margin: 0 0 2rem 0; font-size: 1.25rem;">VolleySequence</h2>
            <nav style="flex: 1;">
                <a href="/" class="nav-tab">
                    <span style="margin-right: 0.5rem;">🔨</span> Sequence Builder
                </a>
                <a href="/dashboard" class="nav-tab">
                    <span style="margin-right: 0.5rem;">📊</span> Dashboard
                </a>
                <div class="nav-tab active">
                    <span style="margin-right: 0.5rem;">🏆</span> Stats
                </div>
            </nav>
        </div>
        
        <!-- Main Content -->
        <div class="content-area">
            <h1>🏆 Stats</h1>
            
            <!-- Internal Tabs -->
            <div class="stats-tabs">
                <div class="stats-tab active" onclick="switchStatsTab('players', this)">PLAYERS</div>
                <div class="stats-tab" onclick="switchStatsTab('teams', this)">TEAMS</div>
                <div class="stats-tab" onclick="switchStatsTab('matches', this)">MATCHES</div>
            </div>
            
            <!-- Tab: Players -->
            <div id="tab-players" class="tab-content active">
                <!-- Global Season & Phase Filter -->
                <div style="display: flex; gap: 1.5rem; margin-bottom: 1.5rem; padding-bottom: 1rem; border-bottom: 1px solid var(--border-color); align-items: flex-end; flex-wrap: wrap;">
                    <div style="min-width: 180px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--accent); font-size: 0.875rem; font-weight: 600;">📅 Season</label>
                        <select id="seasonFilter" onchange="onSeasonChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 2px solid var(--accent); border-radius: 6px; font-weight: 500;">
                            <option value="">-- All seasons --</option>
                        </select>
                    </div>
                    <div style="min-width: 180px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--accent); font-size: 0.875rem; font-weight: 600;">🏁 Phase</label>
                        <select id="stageFilter" onchange="onStageChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 2px solid var(--accent); border-radius: 6px; font-weight: 500;">
                            <option value="">-- All phases --</option>
                        </select>
                    </div>
                    <div style="color: var(--text-secondary); font-size: 0.875rem;">
                    </div>
                </div>
                
                <!-- Filter Row 1: View Mode and Player -->
                <div style="display: flex; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; align-items: flex-end;">
                    <div style="min-width: 160px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">View Mode</label>
                        <select id="viewMode" onchange="onViewModeChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="rankings">Rankings (by sequence)</option>
                            <option value="player">Player Profile</option>
                        </select>
                    </div>
                    <div id="playerFilterContainer" style="min-width: 250px; flex: 1; display: none;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Player</label>
                        <select id="playerFilter" onchange="renderPlayerProfile()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="">-- Select Player --</option>
                        </select>
                    </div>
                    <div id="profileCategoryContainer" style="min-width: 180px; display: none;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Category</label>
                        <select id="profileCategoryFilter" onchange="onProfileCategoryChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="">-- All Categories --</option>
                        </select>
                    </div>
                    <div id="profileSequenceContainer" style="min-width: 250px; display: none; flex: 1;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Sequence</label>
                        <select id="profileSequenceFilter" onchange="renderPlayerProfile()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="">-- All Sequences --</option>
                        </select>
                    </div>

                </div>
                
                <!-- Filter Row 2: Category, Sequence, Records, Sort (for Rankings mode) -->
                <div id="rankingsFilters" style="display: flex; gap: 1rem; margin-bottom: 1.5rem; flex-wrap: wrap;">
                    <div style="min-width: 200px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Category</label>
                        <select id="categoryFilter" onchange="onCategoryChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="">-- All Categories --</option>
                        </select>
                    </div>
                    <div style="min-width: 300px; flex: 1;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Sequence</label>
                        <select id="sequenceFilter" onchange="onSequenceChange()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="">-- All Sequences --</option>
                        </select>
                    </div>
                    <div style="min-width: 120px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Records</label>
                        <select id="recordsLimit" onchange="renderFilteredStats()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="5">5</option>
                            <option value="10" selected>10</option>
                            <option value="25">25</option>
                            <option value="50">50</option>
                            <option value="0">All</option>
                        </select>
                    </div>
                    <div style="min-width: 180px;">
                        <label style="display: block; margin-bottom: 0.5rem; color: var(--text-secondary); font-size: 0.875rem;">Sort By</label>
                        <select id="sortBy" onchange="renderFilteredStats()" style="width: 100%; padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                            <option value="occ_desc">Occurrences ↓</option>
                            <option value="occ_asc">Occurrences ↑</option>
                            <option value="name_asc">Player A-Z</option>
                            <option value="name_desc">Player Z-A</option>
                        </select>
                    </div>  
                </div>
                
                <!-- Stats Display: Rankings Mode -->
                <div class="grid" id="stats-container">
                    <p class="loading">Loading stats...</p>
                </div>
                
                <!-- Stats Display: Player Profile Mode -->
                <div id="player-profile-container" style="display: none;">
                    <div class="card">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
                            <h3 id="player-profile-title" style="margin: 0;">Select a player</h3>
                            <div style="display: flex; gap: 0.5rem; align-items: center;">
                                <label style="color: var(--text-secondary); font-size: 0.875rem;">Sort:</label>
                                <select id="profileSortBy" onchange="renderPlayerProfile()" style="padding: 0.5rem; background: var(--card-bg); color: var(--text-primary); border: 1px solid var(--border-color); border-radius: 6px;">
                                    <option value="occ_desc">Occurrences ↓</option>
                                    <option value="occ_asc">Occurrences ^‘</option>
                                    <option value="seq_asc">Sequence A-Z</option>
                                    <option value="seq_desc">Sequence Z-A</option>
                                    <option value="cat_asc">Category A-Z</option>
                                    <option value="cat_desc">Category Z-A</option>
                                </select>
                            </div>
                        </div>
                        <table id="player-profile-table" style="width: 100%;">
                            <thead>
                                <tr style="border-bottom: 1px solid var(--border-color);">
                                    <th style="text-align: left; padding: 0.5rem;">Sequence</th>
                                    <th style="text-align: left; padding: 0.5rem;">Category</th>
                                    <th style="text-align: right; padding: 0.5rem;">Occurrences</th>
                                </tr>
                            </thead>
                            <tbody id="player-profile-tbody">
                            </tbody>
                        </table>
                    </div>
                    
                    <!-- Performance Chart Section -->
                    <div class="card" style="margin-top: 1rem;">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; flex-wrap: wrap; gap: 1rem;">
                            <h3 style="margin: 0;">📈 Performance by Round</h3>
                            <div style="display: flex; gap: 1rem; align-items: center; flex-wrap: wrap;">
                                <div>
                                    <label style="color: var(--text-secondary); font-size: 0.875rem; margin-right: 0.5rem;">Sequences:</label>
                                    
                                    <div class="multi-select-container" id="chartSequenceContainer">
                                        <div class="multi-select-header" onclick="toggleMultiSelect(event)">
                                            <span id="multiSelectLabel">Select sequences (0)</span>
                                            <span class="arrow"></span>
                                        </div>
                                        <div class="multi-select-options" id="chartSequenceOptions">
                                            <!-- Checkboxes injected by JS -->
                                        </div>
                                    </div>
                                    
                                    <!-- Hidden select to keep logic simple if needed later, or removed definitively -->
                                </div>
                                <button onclick="loadPlayerChart()" style="padding: 0.5rem 1rem; background: var(--accent); color: white; border: none; border-radius: 6px; cursor: pointer;">
                                    🔄 Refresh
                                </button>
                            </div>
                        </div>
                        <div style="position: relative; height: 350px;">
                            <canvas id="playerPerformanceChart"></canvas>
                        </div>
                        <p id="chart-hint" style="color: var(--text-secondary); font-size: 0.875rem; margin-top: 0.5rem; text-align: center;">
                            Wybierz zawodnika i sekwencje, aby zobaczyc wykres formy
                        </p>
                    </div>
                </div>
            </div>
            
            <!-- Tab: Teams -->
            <div id="tab-teams" class="tab-content">
                <div class="card">
                    <h3 style="margin-top:0;">Team Statistics</h3>
                    <p class="loading">Team statistics coming soon...</p>
                </div>
            </div>
            
            <!-- Tab: Matches -->
            <div id="tab-matches" class="tab-content">
                <div class="card">
                    <h3 style="margin-top:0;">Match Statistics</h3>
                    <p class="loading">Match statistics coming soon...</p>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        let ALL_STATS_DATA = {};
        let SELECTED_SEASON = '';
        let SELECTED_STAGE = '';
        
        // Stage labels mapping
        const STAGE_LABELS = {
            'RS': 'Sezon Zasadniczy',
            'PO': 'Play-Off',
            'PU': 'Play-Out',
            'Unknown': 'Nieznane'
        };
        
        async function loadSeasons() {
            try {
                const response = await fetch('/api/available-seasons');
                const data = await response.json();
                const select = document.getElementById('seasonFilter');
                
                data.seasons.forEach(season => {
                    const opt = document.createElement('option');
                    opt.value = season;
                    opt.textContent = season;
                    select.appendChild(opt);
                });
            } catch (err) {
                console.error('Error loading seasons:', err);
            }
        }
        
        async function loadStages() {
            try {
                const response = await fetch('/api/available-stages');
                const data = await response.json();
                const select = document.getElementById('stageFilter');
                
                // Clear existing options except first
                select.innerHTML = '<option value="">-- All phases --</option>';
                
                data.stages.forEach(stage => {
                    const opt = document.createElement('option');
                    opt.value = stage;
                    opt.textContent = STAGE_LABELS[stage] || stage;
                    select.appendChild(opt);
                });
            } catch (err) {
                console.error('Error loading stages:', err);
            }
        }
        
        function onSeasonChange() {
            SELECTED_SEASON = document.getElementById('seasonFilter').value;
            loadStats();  // Reload all data with new filter
        }
        
        function onStageChange() {
            SELECTED_STAGE = document.getElementById('stageFilter').value;
            loadStats();  // Reload all data with new filter
        }
        
        function switchStatsTab(tabId, clickedTab) {
            // Hide all tab content
            document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
            // Show selected tab
            document.getElementById('tab-' + tabId).classList.add('active');
            // Update tab states
            document.querySelectorAll('.stats-tab').forEach(el => el.classList.remove('active'));
            clickedTab.classList.add('active');
        }
        
        const CATEGORY_COLORS = {
            'Atak': '#ef4444', 'Attack': '#ef4444',
            'Przyjecie': '#10b981', 'Reception': '#10b981',
            'Serwis': '#f59e0b', 'Serve': '#f59e0b',
            'Blok': '#8b5cf6', 'Block': '#8b5cf6',
            'Bledy': '#ec4899', 'Errors': '#ec4899',
            'Inne': '#6b7280', 'Other': '#6b7280'
        };
        
        function onCategoryChange() {
            const categorySelect = document.getElementById('categoryFilter');
            const sequenceSelect = document.getElementById('sequenceFilter');
            const selectedCategory = categorySelect.value;
            
            // Clear and repopulate sequence dropdown
            sequenceSelect.innerHTML = '<option value="">-- All Sequences --</option>';
            
            if (selectedCategory && ALL_STATS_DATA[selectedCategory]) {
                ALL_STATS_DATA[selectedCategory].forEach(seq => {
                    const opt = document.createElement('option');
                    opt.value = seq.name;
                    opt.textContent = seq.name + ' (' + seq.occurrences + ')';
                    sequenceSelect.appendChild(opt);
                });
            }
            
            renderFilteredStats();
        }
        
        function onSequenceChange() {
            renderFilteredStats();
        }
        
        function renderFilteredStats() {
            const container = document.getElementById('stats-container');
            const selectedCategory = document.getElementById('categoryFilter').value;
            const selectedSequence = document.getElementById('sequenceFilter').value;
            
            container.innerHTML = '';
            
            // Filter categories
            let categoriesToShow = Object.keys(ALL_STATS_DATA);
            if (selectedCategory) {
                categoriesToShow = [selectedCategory];
            }
            
            categoriesToShow.forEach(category => {
                let seqs = ALL_STATS_DATA[category] || [];
                const color = CATEGORY_COLORS[category] || '#3b82f6';
                
                // Filter sequences if specific one selected
                if (selectedSequence) {
                    seqs = seqs.filter(s => s.name === selectedSequence);
                }
                
                if (seqs.length === 0) return;
                
                const card = document.createElement('div');
                card.className = 'card';
                
                let html = `<h3 style="margin-top:0; color: ${color}; border-left: 4px solid ${color}; padding-left: 0.5rem;">${category}</h3>`;
                
                seqs.forEach(seq => {
                    html += `<div class="seq-box">`;
                    html += `<div class="seq-header"><strong>${seq.name}</strong><span style="color: ${color};">${seq.occurrences} occ.</span></div>`;
                    
                    if (seq.rally_won_by && seq.rally_won_by !== 'Any') {
                        html += `<div style="font-size: 0.75rem; color: var(--text-secondary); margin-bottom: 0.5rem;">Rally won by: ${seq.rally_won_by}</div>`;
                    }
                    
                    if (seq.players && seq.players.length > 0) {
                        const limit = parseInt(document.getElementById('recordsLimit').value) || 0;
                        const sortBy = document.getElementById('sortBy').value;
                        
                        // Sort players
                        let sortedPlayers = [...seq.players];
                        if (sortBy === 'occ_desc') {
                            sortedPlayers.sort((a, b) => b.occurrences - a.occurrences);
                        } else if (sortBy === 'occ_asc') {
                            sortedPlayers.sort((a, b) => a.occurrences - b.occurrences);
                        } else if (sortBy === 'name_asc') {
                            sortedPlayers.sort((a, b) => a.player.localeCompare(b.player));
                        } else if (sortBy === 'name_desc') {
                            sortedPlayers.sort((a, b) => b.player.localeCompare(a.player));
                        }
                        
                        const playersToShow = limit > 0 ? sortedPlayers.slice(0, limit) : sortedPlayers;
                        html += '<table><tbody>';
                        playersToShow.forEach((p, idx) => {
                            html += `<tr>
                                <td style="color: var(--text-secondary);">${idx + 1}.</td>
                                <td>${p.player}</td>
                                <td style="text-align: right; color: ${color};">${p.occurrences}</td>
                            </tr>`;
                        });
                        html += '</tbody></table>';
                    } else {
                        html += '<p style="color: var(--text-secondary); font-size: 0.875rem; margin: 0;">No player data</p>';
                    }
                    
                    html += '</div>';
                });
                
                card.innerHTML = html;
                container.appendChild(card);
            });
            
            if (container.children.length === 0) {
                container.innerHTML = '<p style="color: var(--text-secondary);">No data for selected filters</p>';
            }
        }
        
        async function loadStats() {
            const container = document.getElementById('stats-container');
            const categorySelect = document.getElementById('categoryFilter');
            
            try {
                // Use precomputed stats from sequence_occurrences table (much faster!)
                let url = '/api/stats-by-category';
                const params = [];
                if (SELECTED_SEASON) params.push('season=' + encodeURIComponent(SELECTED_SEASON));
                if (SELECTED_STAGE) params.push('stage=' + encodeURIComponent(SELECTED_STAGE));
                if (params.length > 0) url += '?' + params.join('&');
                
                const response = await fetch(url);
                const data = await response.json();
                
                ALL_STATS_DATA = data;
                
                // Populate category dropdown
                categorySelect.innerHTML = '<option value="">-- All Categories --</option>';
                Object.keys(data).forEach(category => {
                    const opt = document.createElement('option');
                    opt.value = category;
                    opt.textContent = category;
                    categorySelect.appendChild(opt);
                });
                
                // Now fetch precomputed player stats for player dropdown
                const precomputedResp = await fetch('/api/stats-precomputed?limit=500');
                const precomputedData = await precomputedResp.json();
                
                const playerSelect = document.getElementById('playerFilter');
                playerSelect.innerHTML = '<option value="">-- Select Player --</option>';
                precomputedData.players.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.player_name;
                    opt.textContent = p.player_name + ' (' + p.occurrences + ')';
                    playerSelect.appendChild(opt);
                });
                
                renderFilteredStats();
                
            } catch (err) {
                container.innerHTML = '<p style="color: #ef4444;">Error loading stats: ' + err + '</p>';
            }
        }
        
        function onViewModeChange() {
            const mode = document.getElementById('viewMode').value;
            const rankingsFilters = document.getElementById('rankingsFilters');
            const playerFilterContainer = document.getElementById('playerFilterContainer');
            const statsContainer = document.getElementById('stats-container');
            const profileContainer = document.getElementById('player-profile-container');
            
            if (mode === 'rankings') {
                rankingsFilters.style.display = 'flex';
                playerFilterContainer.style.display = 'none';
                document.getElementById('profileCategoryContainer').style.display = 'none';
                document.getElementById('profileSequenceContainer').style.display = 'none';
                statsContainer.style.display = 'grid';
                profileContainer.style.display = 'none';
                renderFilteredStats();
            } else {
                rankingsFilters.style.display = 'none';
                playerFilterContainer.style.display = 'block';
                document.getElementById('profileCategoryContainer').style.display = 'block';
                document.getElementById('profileSequenceContainer').style.display = 'block';
                statsContainer.style.display = 'none';
                profileContainer.style.display = 'block';
                
                // Populate profile category dropdown
                const profileCatSelect = document.getElementById('profileCategoryFilter');
                profileCatSelect.innerHTML = '<option value="">-- All Categories --</option>';
                Object.keys(ALL_STATS_DATA).forEach(category => {
                    const opt = document.createElement('option');
                    opt.value = category;
                    opt.textContent = category;
                    profileCatSelect.appendChild(opt);
                });
                
                // Also populate sequence dropdown initially (all sequences)
                populateProfileSequences('');
                
                renderPlayerProfile();
            }
        }
        
        function onProfileCategoryChange() {
            const selectedCategory = document.getElementById('profileCategoryFilter').value;
            populateProfileSequences(selectedCategory);
            renderPlayerProfile();
        }
        
        function populateProfileSequences(selectedCategory) {
            const seqSelect = document.getElementById('profileSequenceFilter');
            seqSelect.innerHTML = '<option value="">-- All Sequences --</option>';
            
            // Collect all unique sequences (optionally filtered by category)
            const seenNames = new Set();
            
            let categoriesToCheck = selectedCategory ? [selectedCategory] : Object.keys(ALL_STATS_DATA);
            
            categoriesToCheck.forEach(category => {
                const seqs = ALL_STATS_DATA[category] || [];
                seqs.forEach(seq => {
                    if (!seenNames.has(seq.name)) {
                        seenNames.add(seq.name);
                        const opt = document.createElement('option');
                        opt.value = seq.name;
                        opt.textContent = seq.name;
                        seqSelect.appendChild(opt);
                    }
                });
            });
        }
        
        function renderPlayerProfile() {
            const selectedPlayer = document.getElementById('playerFilter').value;
            const title = document.getElementById('player-profile-title');
            const tbody = document.getElementById('player-profile-tbody');
            
            if (!selectedPlayer) {
                title.textContent = 'Select a player';
                tbody.innerHTML = '<tr><td colspan="3" style="color: var(--text-secondary); padding: 1rem;">Choose a player from the dropdown above</td></tr>';
                return;
            }
            
            title.textContent = selectedPlayer;
            
            // Get selected category filter
            const selectedCategory = document.getElementById('profileCategoryFilter').value;
            const selectedSequence = document.getElementById('profileSequenceFilter').value;
            
            // Collect all sequences where this player appears
            const playerStats = [];
            Object.entries(ALL_STATS_DATA).forEach(([category, seqs]) => {
                // Filter by category if selected
                if (selectedCategory && category !== selectedCategory) return;
                
                const color = CATEGORY_COLORS[category] || '#3b82f6';
                seqs.forEach(seq => {
                    // Filter by sequence if selected
                    if (selectedSequence && seq.name !== selectedSequence) return;
                    if (seq.players) {
                        const playerEntry = seq.players.find(p => p.player === selectedPlayer);
                        if (playerEntry) {
                            playerStats.push({
                                sequenceId: seq.id,
                                category: category,
                                sequenceName: seq.name,
                                occurrences: playerEntry.occurrences,
                                color: color
                            });
                        }
                    }
                });
            });
            
            // Sort based on selection
            const sortBy = document.getElementById('profileSortBy').value;
            if (sortBy === 'occ_desc') {
                playerStats.sort((a, b) => b.occurrences - a.occurrences);
            } else if (sortBy === 'occ_asc') {
                playerStats.sort((a, b) => a.occurrences - b.occurrences);
            } else if (sortBy === 'seq_asc') {
                playerStats.sort((a, b) => a.sequenceName.localeCompare(b.sequenceName));
            } else if (sortBy === 'seq_desc') {
                playerStats.sort((a, b) => b.sequenceName.localeCompare(a.sequenceName));
            } else if (sortBy === 'cat_asc') {
                playerStats.sort((a, b) => a.category.localeCompare(b.category));
            } else if (sortBy === 'cat_desc') {
                playerStats.sort((a, b) => b.category.localeCompare(a.category));
            }
            
            // Always update chart selector (even if empty - to clear old data)
            populateChartSequenceSelector(playerStats);
            
            if (playerStats.length === 0) {
                tbody.innerHTML = '<tr><td colspan="3" style="color: var(--text-secondary); padding: 1rem;">No data found for this player</td></tr>';
                return;
            }
            
            let html = '';
            playerStats.forEach(stat => {
                html += `<tr>
                    <td style="padding: 0.5rem;">${stat.sequenceName}</td>
                    <td style="padding: 0.5rem; color: ${stat.color};">${stat.category}</td>
                    <td style="padding: 0.5rem; text-align: right; font-weight: bold; color: ${stat.color};">${stat.occurrences}</td>
                </tr>`;
            });
            
            tbody.innerHTML = html;
        }
        
        function toggleMultiSelect(event) {
            if (event) event.stopPropagation();
            const options = document.getElementById('chartSequenceOptions');
            options.classList.toggle('open');
        }
        
        // Close multi-select when clicking outside
        document.addEventListener('click', function(event) {
            const container = document.getElementById('chartSequenceContainer');
            const options = document.getElementById('chartSequenceOptions');
            if (container && !container.contains(event.target)) {
                options.classList.remove('open');
            }
        });
        
        function updateMultiSelectLabel() {
            const checkboxes = document.querySelectorAll('#chartSequenceOptions input[type="checkbox"]:checked');
            const label = document.getElementById('multiSelectLabel');
            if (checkboxes.length === 0) {
                label.textContent = 'Wybierz sekwencje (0)';
                label.style.color = 'var(--text-secondary)';
            } else {
                label.textContent = `Wybrano sekwencje (${checkboxes.length})`;
                label.style.color = 'var(--accent)';
            }
        }

        function populateChartSequenceSelector(playerStats) {
            const container = document.getElementById('chartSequenceOptions');
            container.innerHTML = '';
            
            // Get unique sequences from player stats
            const seenIds = new Set();
            let count = 0;
            
            playerStats.forEach(stat => {
                if (!seenIds.has(stat.sequenceId)) {
                    seenIds.add(stat.sequenceId);
                    
                    const div = document.createElement('div');
                    div.className = 'multi-select-option';
                    // Allow clicking whole row
                    div.onclick = (e) => {
                         if (e.target.type !== 'checkbox' && e.target.tagName !== 'LABEL') {
                            const cb = div.querySelector('input');
                            cb.checked = !cb.checked;
                            updateMultiSelectLabel();
                            loadPlayerChart();
                         }
                    };
                    
                    const checkbox = document.createElement('input');
                    checkbox.type = 'checkbox';
                    checkbox.value = stat.sequenceId;
                    checkbox.id = 'seq-cb-' + stat.sequenceId;
                    // Handle direct checkbox change
                    checkbox.onchange = () => {
                        updateMultiSelectLabel();
                        loadPlayerChart();
                    };
                    
                    const label = document.createElement('label');
                    label.htmlFor = 'seq-cb-' + stat.sequenceId;
                    label.textContent = stat.sequenceName;
                    label.title = stat.sequenceName; // Tooltip for full name
                    
                    const badge = document.createElement('span');
                    badge.className = 'ms-count-badge';
                    badge.textContent = stat.occurrences;
                    
                    // Auto-select first 3
                    if (count < 3) checkbox.checked = true;
                    
                    div.appendChild(checkbox);
                    div.appendChild(label);
                    div.appendChild(badge);
                    container.appendChild(div);
                    
                    count++;
                }
            });
            
            updateMultiSelectLabel();
            loadPlayerChart();

        }
        
        let playerChart = null;
        
        async function loadPlayerChart() {
            const playerName = document.getElementById('playerFilter').value;
            // Get selected checkboxes
            const checkedBoxes = document.querySelectorAll('#chartSequenceOptions input[type="checkbox"]:checked');
            const hint = document.getElementById('chart-hint');
            
            if (!playerName) {
                hint.textContent = 'Wybierz zawodnika, aby zobaczyc wykres formy';
                hint.style.display = 'block';
                return;
            }
            
            // Get selected sequence IDs
            const selectedIds = Array.from(checkedBoxes).map(cb => cb.value);
            
            if (selectedIds.length === 0) {
                hint.textContent = 'Wybierz przynajmniej jedna sekwencje';
                hint.style.display = 'block';
                return;
            }
            
            hint.style.display = 'none';
            
            try {
                let url = '/api/player-stats-by-round?player_name=' + encodeURIComponent(playerName) + '&sequence_ids=' + selectedIds.join(',');
                if (typeof SELECTED_SEASON !== 'undefined' && SELECTED_SEASON) {
                    url += '&season=' + encodeURIComponent(SELECTED_SEASON);
                }
                const response = await fetch(url);
                const data = await response.json();
                
                renderChart(data);
            } catch (err) {
                console.error('Error loading chart data:', err);
                hint.textContent = 'Blad ladowania danych wykresu';
                hint.style.display = 'block';
            }
        }
        
        const CHART_COLORS = [
            '#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6', 
            '#ec4899', '#06b6d4', '#84cc16', '#f97316', '#6366f1'
        ];
        
        function renderChart(data) {
            const ctx = document.getElementById('playerPerformanceChart').getContext('2d');
            
            // Destroy previous chart if exists
            if (playerChart) {
                playerChart.destroy();
            }
            
            if (!data.sequences || data.sequences.length === 0) {
                document.getElementById('chart-hint').textContent = 'Brak danych do wyswietlenia';
                document.getElementById('chart-hint').style.display = 'block';
                return;
            }
            
            // Prepare datasets
            const datasets = data.sequences.map((seq, idx) => ({
                label: seq.sequence_name,
                data: seq.data.map(d => d.occurrences),
                borderColor: CHART_COLORS[idx % CHART_COLORS.length],
                backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] + '33',
                fill: false,
                tension: 0.3,
                pointRadius: 5,
                pointHoverRadius: 8
            }));
            
            playerChart = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: data.rounds.map(r => 'Kolejka ' + r),
                    datasets: datasets
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: { color: '#f8fafc' }
                        },
                        title: {
                            display: true,
                            text: 'Forma: ' + data.player_name,
                            color: '#f8fafc',
                            font: { size: 16 }
                        }
                    },
                    scales: {
                        x: {
                            ticks: { color: '#94a3b8' },
                            grid: { color: '#334155' }
                        },
                        y: {
                            beginAtZero: true,
                            ticks: { color: '#94a3b8' },
                            grid: { color: '#334155' },
                            title: {
                                display: true,
                                text: 'Wystapienia',
                                color: '#94a3b8'
                            }
                        }
                    }
                }
            });
        }
        
        loadSeasons();
        loadStages();
        loadStats();
    </script>
</body>
</html>
"""

# --- ROUTES ---

@app.route('/stats')
def stats_page():
    """Standalone Stats page."""
    return STATS_TEMPLATE

# === SAVED SEQUENCES API ===

@app.route('/api/stats-precomputed', methods=['GET'])
def get_stats_precomputed():
    """
    Returns player statistics from precomputed sequence_occurrences table.
    Supports filtering by: sequence_id, category, team, season, player_position, setter_position, rally_won_by
    Query params:
      - sequence_id: filter by specific sequence
      - category: filter by sequence category
      - team_id: filter by player's team
      - season: filter by season (e.g., "2024/2025")
      - player_position: filter by player position (e.g., "przyjmujacy")
      - setter_position: filter by setter rotation (1-6)
      - rally_won_by: filter by rally outcome ("SequenceTeam" or "Opponent")
      - limit: max number of players to return (default 50)
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get filter params
    sequence_id = request.args.get('sequence_id')
    category = request.args.get('category')
    team_id = request.args.get('team_id')
    season = request.args.get('season')
    player_position = request.args.get('player_position')
    setter_position = request.args.get('setter_position')
    rally_won_by = request.args.get('rally_won_by')
    limit = request.args.get('limit', 50, type=int)
    
    # Build query
    where_clauses = []
    params = []
    
    if sequence_id:
        where_clauses.append("sequence_id = ?")
        params.append(int(sequence_id))
    if category:
        where_clauses.append("sequence_category = ?")
        params.append(category)
    if team_id:
        where_clauses.append("player_team_id = ?")
        params.append(int(team_id))
    if season:
        where_clauses.append("season = ?")
        params.append(season)
    if player_position:
        where_clauses.append("player_position = ?")
        params.append(player_position)
    if setter_position:
        where_clauses.append("setter_position = ?")
        params.append(int(setter_position))
    if rally_won_by:
        where_clauses.append("rally_won_by = ?")
        params.append(rally_won_by)
    
    where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    
    # Get player stats aggregated (using VIEW for denormalized columns)
    cursor.execute(f"""
        SELECT 
            MIN(player_id) as player_id,
            player_name,
            MAX(player_position) as player_position,
            MAX(player_team_id) as player_team_id,
            MAX(player_team_name) as player_team_name,
            COUNT(*) as occurrences,
            SUM(CASE WHEN rally_won_by = 'SequenceTeam' THEN 1 ELSE 0 END) as wins,
            SUM(CASE WHEN rally_won_by = 'Opponent' THEN 1 ELSE 0 END) as losses
        FROM sequence_occurrences_readable
        {where_sql}
        GROUP BY player_name
        ORDER BY occurrences DESC
        LIMIT ?
    """, params + [limit])
    
    players = []
    for row in cursor.fetchall():
        occ = row['occurrences']
        wins = row['wins'] or 0
        win_rate = (wins / occ * 100) if occ > 0 else 0
        players.append({
            'player_id': row['player_id'],
            'player_name': row['player_name'],
            'player_position': row['player_position'],
            'team_id': row['player_team_id'],
            'team_name': row['player_team_name'],
            'occurrences': occ,
            'wins': wins,
            'losses': row['losses'] or 0,
            'win_rate': round(win_rate, 1)
        })
    
    # Also get summary stats
    cursor.execute(f"""
        SELECT COUNT(*) as total, COUNT(DISTINCT player_id) as unique_players
        FROM sequence_occurrences_readable
        {where_sql}
    """, params)
    summary = cursor.fetchone()
    
    conn.close()
    
    return jsonify({
        'players': players,
        'total_occurrences': summary['total'],
        'unique_players': summary['unique_players']
    })


@app.route('/api/available-seasons', methods=['GET'])
def get_available_seasons():
    """Returns list of available seasons from sequence_occurrences table."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT season FROM sequence_occurrences_readable WHERE season IS NOT NULL ORDER BY season DESC")
    seasons = [row[0] for row in cursor.fetchall()]
    conn.close()
    return jsonify({'seasons': seasons})


@app.route('/api/available-stages', methods=['GET'])
def get_available_stages():
    """Returns list of available match stages (RS=Regular Season, PO=Playoffs, PU=Play-Out)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT stage FROM matches WHERE stage IS NOT NULL AND stage != 'Unknown' ORDER BY stage")
    stages = [row[0] for row in cursor.fetchall()]
    conn.close()
    return jsonify({'stages': stages})


@app.route('/api/player-stats-by-round', methods=['GET'])
def get_player_stats_by_round():
    """
    Returns player stats grouped by round_number for charting.
    Query params:
      - player_name: player to get stats for (required)
      - sequence_ids: comma-separated list of sequence IDs to include (optional, default: all)
      - season: filter by season (optional)
    """
    player_name = request.args.get('player_name')
    if not player_name:
        return jsonify({'error': 'player_name is required'}), 400
    
    sequence_ids_param = request.args.get('sequence_ids', '')
    season = request.args.get('season')
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Build query
    where_clauses = ["player_name = ?"]
    params = [player_name]
    
    if season:
        where_clauses.append("season = ?")
        params.append(season)
    
    # Parse sequence IDs if provided
    sequence_ids = []
    if sequence_ids_param:
        try:
            sequence_ids = [int(x.strip()) for x in sequence_ids_param.split(',') if x.strip()]
        except ValueError:
            pass
    
    if sequence_ids:
        placeholders = ','.join(['?' for _ in sequence_ids])
        where_clauses.append(f"sequence_id IN ({placeholders})")
        params.extend(sequence_ids)
    
    where_sql = " WHERE " + " AND ".join(where_clauses)
    
    # Get occurrences grouped by sequence and round
    cursor.execute(f"""
        SELECT 
            sequence_id,
            sequence_name,
            round_number,
            COUNT(*) as occurrences
        FROM sequence_occurrences_readable
        {where_sql}
        GROUP BY sequence_id, sequence_name, round_number
        ORDER BY sequence_id, CAST(round_number AS INTEGER)
    """, params)
    
    rows = cursor.fetchall()
    conn.close()
    
    # Organize data by sequence
    sequences_data = {}
    all_rounds = set()
    
    for row in rows:
        seq_id = row['sequence_id']
        if seq_id not in sequences_data:
            sequences_data[seq_id] = {
                'sequence_id': seq_id,
                'sequence_name': row['sequence_name'],
                'data': {}
            }
        round_num = row['round_number']
        sequences_data[seq_id]['data'][round_num] = row['occurrences']
        all_rounds.add(round_num)
    
    # Sort rounds numerically
    sorted_rounds = sorted(all_rounds, key=lambda x: int(x) if x.isdigit() else 999)
    
    # Convert to final format
    result_sequences = []
    for seq_data in sequences_data.values():
        data_list = [
            {'round': r, 'occurrences': seq_data['data'].get(r, 0)}
            for r in sorted_rounds
        ]
        result_sequences.append({
            'sequence_id': seq_data['sequence_id'],
            'sequence_name': seq_data['sequence_name'],
            'data': data_list
        })
    
    return jsonify({
        'player_name': player_name,
        'rounds': sorted_rounds,
        'sequences': result_sequences
    })


@app.route('/api/stats-by-category', methods=['GET'])
def get_stats_by_category():
    """
    Returns saved sequences grouped by category with player stats from sequence_occurrences table.
    Now uses precomputed data from sequence_occurrences (full data, not cached 30 limit).
    Supports filtering by season and stage.
    """
    season = request.args.get('season', '')
    stage = request.args.get('stage', '')
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get all sequences
    cursor.execute("""
        SELECT saved_sequence_id as id, name, category, rally_won_by, dominant_step_index
        FROM saved_sequences
        WHERE is_public = 1 OR user_id IS NULL
        ORDER BY category, name
    """)
    sequences = cursor.fetchall()
    
    # Build WHERE clause for occurrences filtering
    occ_where_clauses = []
    occ_params = []
    
    if season:
        occ_where_clauses.append("so.season = ?")
        occ_params.append(season)
    if stage:
        occ_where_clauses.append("m.stage = ?")
        occ_params.append(stage)
    
    occ_join = ""
    occ_where = ""
    if stage:
        # Need to join matches table to filter by stage
        occ_join = " LEFT JOIN matches m ON so.match_external_id = m.match_url_id"
    if occ_where_clauses:
        occ_where = " AND " + " AND ".join(occ_where_clauses)
    
    # For each sequence, get player stats from sequence_occurrences
    by_category = {}
    for seq in sequences:
        category = seq['category'] or 'Other'
        if category not in by_category:
            by_category[category] = []
        
        # Get player stats for this sequence from precomputed table
        cursor.execute(f"""
            SELECT so.player_name as player, COUNT(*) as occurrences
            FROM sequence_occurrences_readable so
            {occ_join}
            WHERE so.sequence_id = ? {occ_where}
            GROUP BY so.player_name
            ORDER BY occurrences DESC
        """, [seq['id']] + occ_params)
        
        players = [{'player': row['player'], 'occurrences': row['occurrences']} 
                   for row in cursor.fetchall()]
        
        # Get total occurrences for this sequence (with filters)
        cursor.execute(f"""
            SELECT COUNT(*) as total FROM sequence_occurrences_readable so
            {occ_join}
            WHERE so.sequence_id = ? {occ_where}
        """, [seq['id']] + occ_params)
        total_occ = cursor.fetchone()['total']
        
        by_category[category].append({
            'id': seq['id'],
            'name': seq['name'],
            'occurrences': total_occ,
            'players': players,
            'rally_won_by': seq['rally_won_by'] or 'Any',
            'dominant_step_index': seq['dominant_step_index'] or 0
        })
    
    conn.close()
    return jsonify(by_category)

@app.route('/sequences', methods=['GET'])
def get_sequences():
    """
    Pobiera liste zapisanych sekwencji.
    Zwraca JSON z sekwencjami pogrupowanymi wg kategorii.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT saved_sequence_id as id, name, category, steps_json, is_public, parent_sequence_id, created_at, dominant_step_index, rally_won_by
        FROM saved_sequences
        WHERE is_public = 1 OR user_id IS NULL
        ORDER BY category, name
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    sequences = []
    for row in rows:
        sequences.append({
            'id': row['id'],
            'name': row['name'],
            'category': row['category'] or 'Other',
            'steps': json.loads(row['steps_json']) if row['steps_json'] else [],
            'is_public': bool(row['is_public']),
            'parent_id': row['parent_sequence_id'],
            'created_at': row['created_at'],
            'dominant_step_index': row['dominant_step_index'] or 0,
            'rally_won_by': row['rally_won_by'] or 'Any'
        })
    
    return jsonify(sequences)


@app.route('/sequences', methods=['POST'])
def save_sequence():
    """
    Zapisuje nowa sekwencje i oblicza cache wynikolw.
    Body: { name, category, steps, is_public }
    """
    data = request.json
    
    if not data.get('name') or not data.get('steps'):
        return jsonify({'error': 'Name and steps are required'}), 400
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        steps = data['steps']
        steps_json = json.dumps(steps)
        
        # Compute cache - use dominant_step_index for player stats
        finder = get_finder()
        events_df = finder.events
        matches = finder.find_sequence(steps, filters={})
        
        # Get dominant step index (default 0 = first step)
        dominant_step_index = data.get('dominant_step_index', 0)
        rally_won_by = data.get('rally_won_by', 'Any')
        
        # Apply rally_won_by filter if specified
        if rally_won_by and rally_won_by != 'Any':
            filters = {'rally_last_team': rally_won_by}
            matches = finder.find_sequence(steps, filters=filters)
        
        # Count players from DOMINANT step (not first step)
        player_stats = {}
        for rally_key, end_idx, matched_team_id in matches:
            # Calculate index of dominant event in the sequence
            base_idx = end_idx - len(steps) + 1
            dominant_idx = min(base_idx + dominant_step_index, end_idx)  # Ensure we don't go past end
            dominant_ev = events_df.iloc[dominant_idx] if dominant_idx >= 0 else events_df.iloc[end_idx]
            player_name = dominant_ev.get('player_name', 'Unknown')
            if player_name and player_name != 'Unknown':
                player_stats[player_name] = player_stats.get(player_name, 0) + 1
        
        player_list = sorted(player_stats.items(), key=lambda x: x[1], reverse=True)[:30]
        cached_players = [{'player': p, 'occurrences': c} for p, c in player_list]
        
        # Get optional parent_id
        parent_id = data.get('parent_id')
        
        # Insert with cache, dominant_step_index, and rally_won_by
        cursor.execute("""
            INSERT INTO saved_sequences (name, category, steps_json, is_public, parent_sequence_id,
                                         cached_occurrences, cached_players_json, cache_updated_at, dominant_step_index, rally_won_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'), ?, ?)
        """, (
            data['name'],
            data.get('category', 'Inne'),
            steps_json,
            1 if data.get('is_public', True) else 0,
            parent_id if parent_id else None,
            len(matches),
            json.dumps(cached_players),
            dominant_step_index,
            rally_won_by
        ))
        conn.commit()
        seq_id = cursor.lastrowid
        conn.close()
        
        return jsonify({'id': seq_id, 'message': 'Sequence created', 'occurrences': len(matches)})
    
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Sekwencja o tej nazwie juz istnieje'}), 409


@app.route('/sequences/<int:seq_id>', methods=['DELETE'])
def delete_sequence(seq_id):
    """
    Usuwa sekwencje po ID.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM saved_sequences WHERE saved_sequence_id = ?", (seq_id,))
    conn.commit()
    
    if cursor.rowcount == 0:
        return jsonify({'error': 'Sequence not found'}), 404
    
    conn.close()
    return jsonify({'message': 'Sequence deleted'})


@app.route('/sequences/<int:seq_id>', methods=['PUT'])
def update_sequence(seq_id):
    """
    Aktualizuje istniejaca sekwencje.
    Body: { name, category, steps, is_public, dominant_step_index, rally_won_by }
    """
    data = request.json
    
    if not data.get('name') or not data.get('steps'):
        return jsonify({'error': 'Nazwa i kroki sa wymagane'}), 400
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        steps = data['steps']
        steps_json = json.dumps(steps)
        
        # Recompute cache
        finder = get_finder()
        events_df = finder.events
        
        dominant_step_index = data.get('dominant_step_index', 0)
        rally_won_by = data.get('rally_won_by', 'Any')
        
        # Apply rally_won_by filter if specified
        filters = {}
        if rally_won_by and rally_won_by != 'Any':
            filters['rally_last_team'] = rally_won_by
        
        matches = finder.find_sequence(steps, filters=filters)
        
        # Count players from DOMINANT step
        player_stats = {}
        for rally_key, end_idx, matched_team_id in matches:
            base_idx = end_idx - len(steps) + 1
            dominant_idx = min(base_idx + dominant_step_index, end_idx)
            dominant_ev = events_df.iloc[dominant_idx] if dominant_idx >= 0 else events_df.iloc[end_idx]
            player_name = dominant_ev.get('player_name', 'Unknown')
            if player_name and player_name != 'Unknown':
                player_stats[player_name] = player_stats.get(player_name, 0) + 1
        
        player_list = sorted(player_stats.items(), key=lambda x: x[1], reverse=True)[:30]
        cached_players = [{'player': p, 'occurrences': c} for p, c in player_list]
        
        parent_id = data.get('parent_id')
        
        cursor.execute("""
            UPDATE saved_sequences 
            SET name = ?, category = ?, steps_json = ?, is_public = ?, parent_sequence_id = ?,
                cached_occurrences = ?, cached_players_json = ?, cache_updated_at = datetime('now'),
                dominant_step_index = ?, rally_won_by = ?
            WHERE saved_sequence_id = ?
        """, (
            data['name'],
            data.get('category', 'Inne'),
            steps_json,
            1 if data.get('is_public', True) else 0,
            parent_id if parent_id else None,
            len(matches),
            json.dumps(cached_players),
            dominant_step_index,
            rally_won_by,
            seq_id
        ))
        
        if cursor.rowcount == 0:
            conn.close()
            return jsonify({'error': 'Sekwencja nie znaleziona'}), 404
        
        conn.commit()
        conn.close()
        
        return jsonify({'id': seq_id, 'message': 'Sequence updated', 'occurrences': len(matches)})
    
    except Exception as e:
        conn.close()
        return jsonify({'error': str(e)}), 500


@app.route('/dashboard/all')
def dashboard_all_sequences():
    """Returns all saved sequences - from cache if no filters, live calculation if filtered."""
    # Get ALL query params
    season_filter = request.args.get('season', '')
    team_filter = request.args.get('team', '')
    match_filter = request.args.get('match_id', '')
    rotation_filter = request.args.get('rotation', '')
    rally_outcome_filter = request.args.get('rally_outcome', '')
    rally_last_team_filter = request.args.get('rally_last_team', '')
    
    # If ANY filters are active, calculate live
    if any([season_filter, team_filter, match_filter, rotation_filter, rally_outcome_filter, rally_last_team_filter]):
        return _calculate_dashboard_live(
            season_filter, team_filter, match_filter, 
            rotation_filter, rally_outcome_filter, rally_last_team_filter
        )
    
    # No filters - return cached data (fast)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT saved_sequence_id as id, name, category, parent_sequence_id, cached_occurrences, cached_players_json, cache_updated_at 
        FROM saved_sequences 
        ORDER BY cached_occurrences DESC
    """)
    sequences = cursor.fetchall()
    conn.close()
    
    results = []
    for seq in sequences:
        results.append({
            'id': seq['id'],
            'name': seq['name'],
            'category': seq['category'] or 'Other',
            'parent_id': seq['parent_sequence_id'],
            'occurrences': seq['cached_occurrences'] or 0,
            'cache_updated_at': seq['cache_updated_at']
        })
    
    return jsonify({
        'sequences': results,
        'players': []
    })


def _calculate_dashboard_live(season_filter, team_filter, match_filter, 
                                rotation_filter, rally_outcome_filter, rally_last_team_filter):
    """Calculate sequence occurrences live with filters - FAST by prefiltering events."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get sequences
    cursor.execute("SELECT saved_sequence_id as id, name, category, steps_json FROM saved_sequences")
    sequences = cursor.fetchall()
    
    # Prefilter events with SQL (MUCH faster than Python filtering)
    where_clauses = []
    params = []
    
    if season_filter:
        where_clauses.append("season = ?")
        params.append(season_filter)
    
    if match_filter:
        where_clauses.append("match_external_id = ?")
        params.append(match_filter)
    
    # For team, rotation, rally_outcome, rally_last_team - pass to find_sequence
    
    if where_clauses:
        where_sql = " WHERE " + " AND ".join(where_clauses)
    else:
        where_sql = ""
    
    # Load filtered events
    events_query = f"""
        SELECT * FROM events
        {where_sql}
        ORDER BY match_id, set_number, rally_number
    """
    
    filtered_events_df = pd.read_sql_query(events_query, conn, params=params if params else None)
    conn.close()
    
    # Create temporary SequenceFinder with filtered events
    if len(filtered_events_df) == 0:
        # No events match filters - return empty results
        return jsonify({'sequences': [], 'players': []})
    
    temp_finder = SequenceFinder(DB_PATH)
    temp_finder.events = filtered_events_df
    
    results = []
    
    # Build remaining filters (team, rotation, rally_outcome, rally_last_team)
    filters = {}
    if team_filter:
        filters['team_name'] = team_filter
    if rotation_filter:
        filters['rotation_number'] = rotation_filter
    if rally_outcome_filter:
        filters['rally_outcome'] = rally_outcome_filter
    if rally_last_team_filter:
        filters['rally_last_team'] = rally_last_team_filter
    
    for seq in sequences:
        steps = json.loads(seq['steps_json'])
        matches = temp_finder.find_sequence(steps, filters=filters)
        
        results.append({
            'id': seq['id'],
            'name': seq['name'],
            'category': seq['category'] or 'Other',
            'occurrences': len(matches)
        })
    
    # Sort by occurrences desc
    results.sort(key=lambda x: x['occurrences'], reverse=True)
    
    return jsonify({
        'sequences': results,
        'players': []
    })


@app.route('/dashboard/players/<int:seq_id>')
def dashboard_players_for_sequence(seq_id):
    """Returns cached player stats for a specific sequence."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT cached_players_json FROM saved_sequences WHERE saved_sequence_id = ?", (seq_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row or not row['cached_players_json']:
        return jsonify([])
    
    return jsonify(json.loads(row['cached_players_json']))


@app.route('/dashboard/refresh', methods=['POST'])
def refresh_cache():
    """Recalculates cache for all sequences."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT saved_sequence_id as id, steps_json, dominant_step_index FROM saved_sequences")
    sequences = cursor.fetchall()
    
    finder = get_finder()
    events_df = finder.events
    
    for seq in sequences:
        steps = json.loads(seq['steps_json'])
        matches = finder.find_sequence(steps, filters={})
        
        # Get dominant step index (default 0 = first step)
        dominant_step_index = seq['dominant_step_index'] or 0
        
        # Count players from DOMINANT step
        player_stats = {}
        for rally_key, end_idx, matched_team_id in matches:
            base_idx = end_idx - len(steps) + 1
            dominant_idx = min(base_idx + dominant_step_index, end_idx)
            dominant_ev = events_df.iloc[dominant_idx] if dominant_idx >= 0 else events_df.iloc[end_idx]
            player_name = dominant_ev.get('player_name', 'Unknown')
            if player_name and player_name != 'Unknown':
                player_stats[player_name] = player_stats.get(player_name, 0) + 1
        
        player_list = sorted(player_stats.items(), key=lambda x: x[1], reverse=True)[:30]
        cached_players = [{'player': p, 'occurrences': c} for p, c in player_list]
        
        cursor.execute("""
            UPDATE saved_sequences 
            SET cached_occurrences = ?, cached_players_json = ?, cache_updated_at = datetime('now')
            WHERE saved_sequence_id = ?
        """, (len(matches), json.dumps(cached_players), seq['id']))
    
    conn.commit()
    conn.close()
    
    return jsonify({'message': f'Cache refreshed for {len(sequences)} sequences'})


@app.route('/dashboard/analyze', methods=['POST'])
def dashboard_analyze():
    """
    Analizuje sekwencje i zwraca statystyki per-player.
    """
    data = request.json
    steps = data.get('steps', [])
    filters = data.get('filters', {})
    dominant_step_index = data.get('dominant_step_index', 0)
    
    finder = get_finder()
    matches_found = finder.find_sequence(steps, filters=filters)
    
    # Agregacja per-player from DOMINANT step
    player_stats = {}  # player_name -> {count, wins, team_name}
    team_stats = {}    # team_name -> count
    
    events_df = finder.events
    
    for rally_key, end_idx, matched_team_id in matches_found:
        # Use dominant step for player stats
        base_idx = end_idx - len(steps) + 1
        dominant_idx = min(base_idx + dominant_step_index, end_idx)
        dominant_ev = events_df.iloc[dominant_idx] if dominant_idx >= 0 else events_df.iloc[end_idx]
        player_name = dominant_ev.get('player_name', 'Unknown')
        team_name = dominant_ev.get('team_name', 'Unknown')
        
        if player_name and player_name != 'Unknown':
            if player_name not in player_stats:
                player_stats[player_name] = {'count': 0, 'wins': 0, 'team_name': team_name}
            player_stats[player_name]['count'] += 1
            
            # Check win
            for k in range(end_idx, len(events_df)):
                ev = events_df.iloc[k]
                if (ev['match_id'], ev['set_number'], ev['rally_number']) != rally_key:
                    break
                res = str(ev['result'])
                if res == 'POINT' and ev['team_id'] == matched_team_id:
                    player_stats[player_name]['wins'] += 1
                    break
                elif res == 'ERROR' and ev['team_id'] != matched_team_id:
                    player_stats[player_name]['wins'] += 1
                    break
        
        # Team stats
        if team_name and team_name != 'Unknown':
            team_stats[team_name] = team_stats.get(team_name, 0) + 1
    
    # Format response
    player_list = []
    for name, stats in player_stats.items():
        win_rate = (stats['wins'] / stats['count'] * 100) if stats['count'] > 0 else 0
        player_list.append({
            'player_name': name,
            'team_name': stats['team_name'],
            'count': stats['count'],
            'wins': stats['wins'],
            'win_rate': win_rate
        })
    
    # Sort by count desc
    player_list.sort(key=lambda x: x['count'], reverse=True)
    
    team_list = [{'team_name': t, 'count': c} for t, c in team_stats.items()]
    team_list.sort(key=lambda x: x['count'], reverse=True)
    
    return jsonify({
        'total_occurrences': len(matches_found),
        'player_stats': player_list,
        'team_stats': team_list
    })

# === DASHBOARD API ===

@app.route('/api/saved_sequences')
def api_saved_sequences():
    """Return all saved sequences for dashboard graph with live occurrence counts."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Use LEFT JOIN to get live counts from sequence_occurrences table
    cursor.execute("""
        SELECT 
            ss.saved_sequence_id, 
            ss.name, 
            ss.category, 
            ss.parent_sequence_id, 
            COALESCE(occ.live_count, 0) as cached_occurrences,
            ss.rally_won_by
        FROM saved_sequences ss
        LEFT JOIN (
            SELECT sequence_id, COUNT(*) as live_count
            FROM sequence_occurrences
            GROUP BY sequence_id
        ) occ ON ss.saved_sequence_id = occ.sequence_id
        WHERE ss.is_public = 1
        ORDER BY ss.saved_sequence_id
    """)
    
    sequences = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify(sequences)


@app.route('/dashboard')
def dashboard():
    """Dashboard with interactive sequence flow graph."""
    return render_template('dashboard.html')


# === MAIN PAGES ===

@app.route('/')
def index():
    # Fetch options from DB to pass to frontend
    options, teams, players, players_by_team, matches, seasons = get_valid_options()
    return render_template_string(HTML_TEMPLATE, valid_options=options, teams=teams, players=players, players_by_team=players_by_team, matches=matches, seasons=seasons)

@app.route('/analyze', methods=['POST'])
def analyze():
    # Expecting { steps: [...], filters: {...} }
    data = request.json
    
    # Handle both old format (list of steps) and new format (dict)
    if isinstance(data, list):
        steps = data
        filters = {}
    else:
        steps = data.get('steps', [])
        filters = data.get('filters', {})

    print(f"Analyzing sequence: {steps} with filters: {filters}", flush=True)
    
    # Use cached finder instance for performance
    finder = get_finder()
    # Pass filters to find_sequence
    matches = finder.find_sequence(steps, filters=filters)
    print(f"Found {len(matches)} matches", flush=True)
    
    # Analyze Next Events
    # We want to aggregate by (Action, Result) for the Tree
    next_event_counts = {} # (Action, Result) -> Count
    
    events_df = finder.events
    wins = 0
    losses = 0
    
    if matches:
        for rally_key, end_idx, matched_team_id in matches:
            # Last matched event info
            last_ev = events_df.iloc[end_idx]
            last_team_id = last_ev['team_id']
            
            # Log the NEXT event if it exists (what happens after the sequence?)
            if end_idx + 1 < len(events_df):
                next_ev = events_df.iloc[end_idx + 1]
                if (next_ev['match_id'], next_ev['set_number'], next_ev['rally_number']) == rally_key:
                    next_act = next_ev['action_type']
                    next_res = str(next_ev['result']) if next_ev['result'] is not None else 'None'
                    prefix = "TEAM" if next_ev['team_id'] == last_team_id else "OPP"
                    if next_act:
                        key = (f"{prefix} {next_act}", next_res)
                        next_event_counts[key] = next_event_counts.get(key, 0) + 1
            else:
                # End of rally after this step
                key = ("END_OF_RALLY", "")
                next_event_counts[key] = next_event_counts.get(key, 0) + 1
            
            # Winner logic
            for k in range(end_idx, len(events_df)):
                ev = events_df.iloc[k]
                if (ev['match_id'], ev['set_number'], ev['rally_number']) != rally_key: break
                
                res = str(ev['result'])
                if res in ['POINT', 'ERROR'] and ev['result'] is not None:
                    last_team_id = events_df.iloc[end_idx]['team_id']
                    
                    winner = None
                    if res == 'POINT': winner = ev['team_id']
                    elif res == 'ERROR':
                        if ev['team_id'] != last_team_id: winner = last_team_id
                        else: winner = 'OPPONENT'
                    
                    if winner == last_team_id: wins += 1
                    elif winner == 'OPPONENT' or winner == None: losses += 1
                    break
    

    
    # Format for JSON
    detailed_next = []
    for (act, res), count in next_event_counts.items():
        detailed_next.append({
            'action': act,
            'result': res,
            'count': count
        })
    
    # Sort by count desc
    detailed_next.sort(key=lambda x: x['count'], reverse=True)

    response = {
        'count': len(matches),
        'detailed_next': detailed_next,
        'win_prob': {'wins': wins, 'losses': losses}
    }
        
    return jsonify(response)


if __name__ == '__main__':
    print("Starting Flask server on http://localhost:5000", flush=True)
    app.run(debug=True, port=5000, use_reloader=False)
