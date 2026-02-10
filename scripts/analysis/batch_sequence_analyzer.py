"""
Batch Sequence Analyzer - analyzes all saved sequences and stores results with full context.

This script:
1. Loads all sequences from saved_sequences
2. For each sequence, finds all occurrences in events
3. Enriches each occurrence with context (match, player, team, rotation)
4. Stores results in sequence_occurrences table
"""
import sqlite3
import json
import sys
import os
import logging
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from volley.sequence_finder import SequenceFinder

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
                       "data", "volley_fanatics.db")

# Debug logger setup
DEBUG_LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
                              "debug_batch_analyzer.log")
debug_logger = None

def setup_debug_logging():
    """Setup debug logging to file."""
    global debug_logger
    debug_logger = logging.getLogger('batch_analyzer_debug')
    debug_logger.setLevel(logging.DEBUG)
    
    # Remove existing handlers
    debug_logger.handlers = []
    
    # File handler
    fh = logging.FileHandler(DEBUG_LOG_PATH, mode='w', encoding='utf-8')
    fh.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    fh.setFormatter(formatter)
    debug_logger.addHandler(fh)
    
    debug_logger.info(f"Debug logging started. Log file: {DEBUG_LOG_PATH}")
    return debug_logger

def log_debug(msg):
    """Log debug message if debug mode is enabled."""
    if debug_logger:
        debug_logger.debug(msg)


def create_table_if_not_exists(conn):
    """Create sequence_occurrences table if it doesn't exist."""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sequence_occurrences (
            sequence_occurrence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sequence_id INTEGER NOT NULL,
            player_id INTEGER,
            player_team_id INTEGER,
            match_id INTEGER,
            set_number INTEGER,
            score_home INTEGER,
            score_away INTEGER,
            rally_won_by TEXT,
            setter_position INTEGER,
            event_ids_json TEXT,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(sequence_id) REFERENCES saved_sequences(saved_sequence_id),
            FOREIGN KEY(player_id) REFERENCES players(player_id),
            FOREIGN KEY(player_team_id) REFERENCES teams(team_id),
            FOREIGN KEY(match_id) REFERENCES matches(match_id)
        )
    """)
    
    # Create indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_sequence ON sequence_occurrences(sequence_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_player ON sequence_occurrences(player_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_match ON sequence_occurrences(match_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_seqocc_team ON sequence_occurrences(player_team_id)")
    
    conn.commit()
    print("Table sequence_occurrences created/verified.", flush=True)


def load_saved_sequences(conn):
    """Load all saved sequences from database."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT saved_sequence_id as id, name, category, steps_json, dominant_step_index, rally_won_by
        FROM saved_sequences
    """)
    return cursor.fetchall()


def get_match_context(conn, match_external_id):
    """Get full match context by external ID."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT m.match_id, m.match_url_id, m.date, m.home_team_id, m.away_team_id,
               m.phase, m.stage, m.season,
               h.name as home_team_name, a.name as away_team_name
        FROM matches m
        LEFT JOIN teams h ON m.home_team_id = h.team_id
        LEFT JOIN teams a ON m.away_team_id = a.team_id
        WHERE m.match_url_id = ?
    """, (match_external_id,))
    return cursor.fetchone()


def get_player_position(conn, player_name, season):
    """Get player position (role) from players table."""
    cursor = conn.cursor()
    
    log_debug(f"Looking up player: '{player_name}' for season: '{season}'")
    
    cursor.execute("""
        SELECT player_id, position FROM players
        WHERE name = ? AND season = ?
        LIMIT 1
    """, (player_name, season))
    result = cursor.fetchone()
    if result:
        log_debug(f"  -> FOUND (with season): player_id={result[0]}, position={result[1]}")
        return result[0], result[1]  # id, position
    
    log_debug(f"  -> Not found with season, trying without season...")
    
    # Try without season
    cursor.execute("""
        SELECT player_id, position FROM players
        WHERE name = ?
        LIMIT 1
    """, (player_name,))
    result = cursor.fetchone()
    
    if result:
        log_debug(f"  -> FOUND (without season): player_id={result[0]}, position={result[1]}")
        return result[0], result[1]
    
    # Log similar names for debugging (only if player_name has content)
    name_parts = player_name.split() if player_name else []
    if name_parts:
        cursor.execute("""
            SELECT player_id, name, season FROM players
            WHERE name LIKE ? OR name LIKE ?
            LIMIT 5
        """, (f"%{name_parts[-1]}%", f"{name_parts[0]}%"))
        similar = cursor.fetchall()
        if similar:
            log_debug(f"  -> NOT FOUND! Similar players in DB: {similar}")
        else:
            log_debug(f"  -> NOT FOUND! No similar players found.")
    else:
        log_debug(f"  -> NOT FOUND! Player name is empty or whitespace.")
    
    return (None, None)


def get_setter_position(finder, match_id, set_number, rally_number, team_id):
    """Get setter position (1-6) from rotations."""
    rotation_data = finder.rotations[
        (finder.rotations['match_id'] == match_id) &
        (finder.rotations['set_number'] == set_number) &
        (finder.rotations['rally_number'] == rally_number) &
        (finder.rotations['team_id'] == team_id)
    ]
    
    if len(rotation_data) > 0:
        return finder._get_rotation_number(rotation_data.iloc[0])
    return None


def determine_rally_winner(finder, rally_key, sequence_team_id):
    """Determine who won the rally."""
    match_id, set_number, rally_number = rally_key
    
    # Get all events in this rally
    rally_events = finder.events[
        (finder.events['match_id'] == match_id) &
        (finder.events['set_number'] == set_number) &
        (finder.events['rally_number'] == rally_number)
    ]
    
    for _, ev in rally_events.iterrows():
        result = str(ev['result'])
        if result == 'POINT':
            if ev['team_id'] == sequence_team_id:
                return 'SequenceTeam'
            else:
                return 'Opponent'
        elif result == 'ERROR':
            if ev['team_id'] == sequence_team_id:
                return 'Opponent'
            else:
                return 'SequenceTeam'
    
    return None


def analyze_sequence(finder, conn, seq_id, seq_name, seq_category, steps_json, dominant_step_index):
    """Analyze a single sequence and store all occurrences."""
    steps = json.loads(steps_json)
    
    log_debug(f"\n{'='*60}")
    log_debug(f"Analyzing sequence: {seq_name} (ID: {seq_id}, category: {seq_category})")
    log_debug(f"Steps: {steps}")
    log_debug(f"Dominant step index: {dominant_step_index}")
    
    # Find all matches
    occurrences = finder.find_sequence(steps)
    
    log_debug(f"Found {len(occurrences) if occurrences else 0} occurrences")
    
    if not occurrences:
        return 0, 0
    
    cursor = conn.cursor()
    count = 0
    null_player_count = 0
    
    for rally_key, end_idx, matched_team_id in occurrences:
        match_id, set_number, rally_number = rally_key
        # Convert numpy int64 to native Python int for SQLite
        set_number = int(set_number)
        
        # Get the dominant step event
        n_steps = len(steps)
        start_idx = end_idx - n_steps + 1
        dominant_idx = start_idx + (dominant_step_index or 0)
        
        # Ensure dominant_idx is within bounds
        if dominant_idx > end_idx:
            dominant_idx = end_idx
        
        dominant_event = finder.events.loc[dominant_idx]
        
        # Get match context
        match_external_id = dominant_event['match_external_id']
        match_context = get_match_context(conn, match_external_id)
        
        if not match_context:
            log_debug(f"  [SKIP] No match context for match_external_id: {match_external_id}")
            continue
        
        db_match_id, _, match_date, home_team_id, away_team_id, round_number, phase, season, home_team_name, away_team_name = match_context
        
        # Player info - prefer player_id from event (already scraped), fallback to name lookup
        player_name = dominant_event['player_name']
        player_team_id = dominant_event['team_id']
        player_team_name = dominant_event['team_name']
        
        # Use player_id directly from event if available (more reliable!)
        event_player_id = dominant_event.get('player_id')
        if event_player_id is not None and not (isinstance(event_player_id, float) and str(event_player_id) == 'nan'):
            player_id = int(event_player_id)
        else:
            # Fallback to name lookup
            player_id, _ = get_player_position(conn, player_name, season)
        
        # Log occurrence details
        log_debug(f"  Occurrence #{count+1}:")
        log_debug(f"    Match: {home_team_name} vs {away_team_name} (ID: {db_match_id}, external: {match_external_id})")
        log_debug(f"    Season: {season}, Set: {set_number}, Rally: {rally_number}")
        log_debug(f"    Player name from event: '{player_name}'")
        log_debug(f"    Player team: {player_team_name} (ID: {player_team_id})")
        log_debug(f"    Player ID from event: {event_player_id}, resolved: {player_id}")
        
        if player_id is None:
            null_player_count += 1
            log_debug(f"    *** WARNING: player_id is NULL! ***")
            log_debug(f"    Dominant event details: {dict(dominant_event)}")
        
        # Score at the time (convert to native Python int)
        score_home = int(dominant_event.get('score_home_at_time', 0) or 0)
        score_away = int(dominant_event.get('score_away_at_time', 0) or 0)
        
        # Get setter position
        setter_position = get_setter_position(finder, match_id, set_number, rally_number, player_team_id)
        
        # Determine rally winner
        rally_won_by = determine_rally_winner(finder, rally_key, player_team_id)
        
        # Collect event IDs in this sequence (convert to native Python int)
        event_ids = []
        for i in range(start_idx, end_idx + 1):
            event_id = finder.events.loc[i]['id']
            event_ids.append(int(i) if event_id is None else int(event_id))
        
        # Insert occurrence (optimized: only IDs, no redundant names)
        cursor.execute("""
            INSERT INTO sequence_occurrences (
                sequence_id, player_id, player_team_id, match_id,
                set_number, score_home, score_away, rally_won_by,
                setter_position, event_ids_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            seq_id, player_id, player_team_id, db_match_id,
            set_number, score_home, score_away, rally_won_by,
            setter_position, json.dumps(event_ids)
        ))
        
        count += 1
    
    log_debug(f"Sequence summary: {count} occurrences, {null_player_count} with NULL player_id")
    
    conn.commit()
    return count, null_player_count


def clear_occurrences(conn, sequence_id=None):
    """Clear existing occurrences before re-analyzing."""
    cursor = conn.cursor()
    if sequence_id:
        cursor.execute("DELETE FROM sequence_occurrences WHERE sequence_id = ?", (sequence_id,))
    else:
        cursor.execute("DELETE FROM sequence_occurrences")
    conn.commit()


def analyze_all_sequences(clear_first=True, debug=False, mode=None):
    """Main function to analyze all sequences.
    
    Args:
        clear_first: DEPRECATED - use mode parameter instead
        debug: If True, enable detailed logging to debug_batch_analyzer.log
        mode: Analysis mode - one of:
            - 'replace': Clear all and rebuild (default if clear_first=True)
            - 'new_matches': Only analyze matches without existing occurrences
            - 'new_sequences': Only analyze sequences without any occurrences
            - None: Use clear_first for backward compatibility
    
    Returns:
        dict with analysis results
    """
    # Handle backward compatibility
    if mode is None:
        mode = 'replace' if clear_first else 'new_matches'
    
    # Setup debug logging if requested
    if debug:
        setup_debug_logging()
        print(f"Debug logging enabled. Log file: {DEBUG_LOG_PATH}", flush=True)
        log_debug(f"Database path: {DB_PATH}")
    
    print(f"Using database: {DB_PATH}", flush=True)
    print(f"Mode: {mode}", flush=True)
    print("Connecting to database...", flush=True)
    
    conn = sqlite3.connect(DB_PATH)
    
    # Create table
    create_table_if_not_exists(conn)
    cursor = conn.cursor()
    
    # Get analyzed matches (for new_matches mode)
    analyzed_match_ids = set()
    if mode == 'new_matches':
        cursor.execute("SELECT DISTINCT match_id FROM sequence_occurrences WHERE match_id IS NOT NULL")
        analyzed_match_ids = {row[0] for row in cursor.fetchall()}
        print(f"Already analyzed: {len(analyzed_match_ids)} matches", flush=True)
    
    # Get analyzed sequences (for new_sequences mode)
    analyzed_sequence_ids = set()
    if mode == 'new_sequences':
        cursor.execute("SELECT DISTINCT sequence_id FROM sequence_occurrences")
        analyzed_sequence_ids = {row[0] for row in cursor.fetchall()}
        print(f"Already analyzed: {len(analyzed_sequence_ids)} sequences", flush=True)
    
    # Initialize SequenceFinder
    print("Loading events data... (this may take a while)", flush=True)
    finder = SequenceFinder(DB_PATH)
    
    # Filter events for new_matches mode
    if mode == 'new_matches' and analyzed_match_ids:
        original_count = len(finder.events)
        finder.events = finder.events[~finder.events['match_id'].isin(analyzed_match_ids)]
        print(f"Filtered to {len(finder.events)} events (from {original_count}, excluded {original_count - len(finder.events)} from already analyzed matches)", flush=True)
    else:
        print(f"Loaded {len(finder.events)} events", flush=True)
    
    # Load sequences
    sequences = load_saved_sequences(conn)
    print(f"Found {len(sequences)} saved sequences", flush=True)
    
    # Filter sequences for new_sequences mode
    if mode == 'new_sequences':
        sequences = [s for s in sequences if s[0] not in analyzed_sequence_ids]
        print(f"Filtered to {len(sequences)} new sequences", flush=True)
    
    # Clear for replace mode
    if mode == 'replace':
        print("Clearing existing occurrences...", flush=True)
        clear_occurrences(conn)
        print("Cleared.", flush=True)
    
    total_occurrences = 0
    total_null_players = 0
    sequences_with_null_players = []
    
    for i, (seq_id, seq_name, seq_category, steps_json, dominant_step_index, rally_won_by) in enumerate(sequences, 1):
        print(f"\n[{i}/{len(sequences)}] Analyzing: {seq_name} ({seq_category})...", flush=True)
        
        count, null_count = analyze_sequence(finder, conn, seq_id, seq_name, seq_category, steps_json, dominant_step_index)
        total_occurrences += count
        total_null_players += null_count
        
        if null_count > 0:
            sequences_with_null_players.append((seq_name, count, null_count))
        
        null_info = f" ({null_count} NULL player_id!)" if null_count > 0 else ""
        print(f"  -> Found {count} occurrences{null_info} (total: {total_occurrences})", flush=True)
    
    conn.close()
    
    print(f"\n{'='*50}", flush=True)
    print(f"Analysis complete!", flush=True)
    print(f"Mode: {mode}", flush=True)
    print(f"Total sequences analyzed: {len(sequences)}", flush=True)
    print(f"Total new occurrences stored: {total_occurrences}", flush=True)
    
    if total_null_players > 0:
        print(f"\n{'='*50}", flush=True)
        print(f"WARNING: {total_null_players} occurrences have NULL player_id!", flush=True)
        print(f"Affected sequences:", flush=True)
        for seq_name, count, null_count in sequences_with_null_players:
            print(f"  - {seq_name}: {null_count}/{count} ({100*null_count/count:.1f}%)", flush=True)
        
        if debug:
            print(f"\nSee {DEBUG_LOG_PATH} for detailed debug information.", flush=True)
            log_debug(f"\n{'='*60}")
            log_debug(f"SUMMARY: {total_null_players} occurrences with NULL player_id")
            log_debug(f"Affected sequences: {sequences_with_null_players}")
    
    return {
        'mode': mode,
        'sequences_analyzed': len(sequences),
        'occurrences_added': total_occurrences,
        'null_player_count': total_null_players
    }


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Batch Sequence Analyzer')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging to file')
    parser.add_argument('--mode', choices=['replace', 'new_matches', 'new_sequences'], 
                        default='replace', help='Analysis mode (default: replace)')
    parser.add_argument('--no-clear', action='store_true', 
                        help='DEPRECATED: use --mode new_matches instead')
    args = parser.parse_args()
    
    # Support legacy --no-clear
    if args.no_clear and args.mode == 'replace':
        args.mode = 'new_matches'
    
    analyze_all_sequences(mode=args.mode, debug=args.debug)

