"""
Scraper service - wrapper around existing scrapers.
"""
import subprocess
import sqlite3
import os
import time
import sys

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.path.join(BASE_DIR, 'data', 'volley_fanatics.db')
SCRAPERS_PATH = os.path.join(BASE_DIR, 'scripts', 'scrapers')

# Add scrapers to path for imports
sys.path.insert(0, SCRAPERS_PATH)
sys.path.insert(0, os.path.join(BASE_DIR, 'scripts'))
sys.path.insert(0, BASE_DIR)


def extract_lineups_from_driver(driver, By, set_number, match_id, external_match_id, 
                                  home_team_id, away_team_id, season, conn):
    """
    Extract starting lineups from the widget's court container.
    Uses the same logic as lineup_scraper.py but in-session.
    
    Returns list of lineup dicts to be saved.
    """
    lineups = []
    cursor = conn.cursor()
    
    try:
        # Get team rosters for matching
        cursor.execute("SELECT jersey_number FROM players WHERE team_id = ?", (home_team_id,))
        home_roster = {row[0] for row in cursor.fetchall()}
        
        cursor.execute("SELECT jersey_number FROM players WHERE team_id = ?", (away_team_id,))
        away_roster = {row[0] for row in cursor.fetchall()}
        
        # Find court containers
        court_containers = driver.find_elements(By.CSS_SELECTOR, "vsw-court-new-play-by-play")
        
        valid_court_teams = []
        for container in court_containers:
            teams = container.find_elements(By.CSS_SELECTOR, ".court-team-players")
            current_valid_teams = []
            for t in teams:
                if t.find_elements(By.CSS_SELECTOR, ".player") or t.find_elements(By.CSS_SELECTOR, ".shirt-number"):
                    current_valid_teams.append(t)
            
            if len(current_valid_teams) >= 2:
                valid_court_teams = current_valid_teams
                break
        
        if len(valid_court_teams) < 2:
            return lineups
        
        # Extract jersey numbers from each side
        def extract_numbers_from_side(side_element):
            numbers = []
            for pos in range(1, 7):
                try:
                    zone_el = side_element.find_element(By.CSS_SELECTOR, f".zone-{pos}")
                    number_el = None
                    try:
                        number_el = zone_el.find_element(By.CSS_SELECTOR, ".shirt-number")
                    except:
                        try:
                            number_el = zone_el.find_element(By.CSS_SELECTOR, ".badge-number")
                        except:
                            pass
                    if number_el:
                        txt = number_el.text.strip()
                        if txt.isdigit():
                            numbers.append((pos, int(txt)))
                except:
                    pass
            return numbers
        
        numbers_0 = extract_numbers_from_side(valid_court_teams[0])
        numbers_1 = extract_numbers_from_side(valid_court_teams[1])
        
        # Match sides to teams based on roster overlap
        nums_0 = [n[1] for n in numbers_0]
        nums_1 = [n[1] for n in numbers_1]
        
        matches_0_home = len(set(nums_0) & home_roster)
        matches_1_home = len(set(nums_1) & home_roster)
        matches_0_away = len(set(nums_0) & away_roster)
        matches_1_away = len(set(nums_1) & away_roster)
        
        side_0_team_id = None
        side_1_team_id = None
        
        if matches_0_home > matches_0_away:
            side_0_team_id = home_team_id
        elif matches_0_away > matches_0_home:
            side_0_team_id = away_team_id
            
        if matches_1_home > matches_1_away:
            side_1_team_id = home_team_id
        elif matches_1_away > matches_1_home:
            side_1_team_id = away_team_id
            
        if side_0_team_id and not side_1_team_id:
            side_1_team_id = away_team_id if side_0_team_id == home_team_id else home_team_id
        elif side_1_team_id and not side_0_team_id:
            side_0_team_id = away_team_id if side_1_team_id == home_team_id else home_team_id
        
        if not (side_0_team_id and side_1_team_id and side_0_team_id != side_1_team_id):
            return lineups
        
        # Process and create lineup entries
        def process_side(numbers_list, team_id):
            side_lineups = []
            for pos, jersey_number in numbers_list:
                cursor.execute("SELECT player_id FROM players WHERE team_id = ? AND jersey_number = ?", 
                             (team_id, jersey_number))
                row = cursor.fetchone()
                if row:
                    player_id = row[0]
                    # Check if already exists
                    cursor.execute("""
                        SELECT 1 FROM set_lineups 
                        WHERE match_id=? AND set_number=? AND team_id=? AND position=?
                    """, (match_id, set_number, team_id, pos))
                    if not cursor.fetchone():
                        side_lineups.append({
                            'match_id': match_id,
                            'match_external_id': external_match_id,
                            'set_number': set_number,
                            'team_id': team_id,
                            'player_id': player_id,
                            'position': pos,
                            'season': season
                        })
            return side_lineups
        
        lineups.extend(process_side(numbers_0, side_0_team_id))
        lineups.extend(process_side(numbers_1, side_1_team_id))
        
    except Exception as e:
        # Don't fail the whole scrape if lineups extraction fails
        print(f"Warning: Could not extract lineups for set {set_number}: {e}")
    
    return lineups


class ScraperService:
    """Service layer for scraping operations."""
    
    @staticmethod
    def get_db_stats():
        """Get database statistics for dashboard."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        stats = {}
        
        # Total matches
        c.execute("SELECT COUNT(*) FROM matches")
        stats['total_matches'] = c.fetchone()[0]
        
        # Finished matches
        c.execute("SELECT COUNT(*) FROM matches WHERE status = 'FINISHED'")
        stats['finished_matches'] = c.fetchone()[0]
        
        # Total events
        c.execute("SELECT COUNT(*) FROM events")
        stats['total_events'] = c.fetchone()[0]
        
        # Total players
        c.execute("SELECT COUNT(*) FROM players")
        stats['total_players'] = c.fetchone()[0]
        
        # Total teams
        c.execute("SELECT COUNT(*) FROM teams")
        stats['total_teams'] = c.fetchone()[0]
        
        # Last match date
        c.execute("SELECT MAX(date) FROM matches")
        stats['last_match_date'] = c.fetchone()[0]
        
        # Matches without events - use LEFT JOIN for better index usage
        c.execute("""
            SELECT COUNT(*) FROM matches m 
            LEFT JOIN (SELECT DISTINCT match_id FROM events) e ON e.match_id = m.match_id
            WHERE e.match_id IS NULL
            AND m.status = 'FINISHED'
        """)
        stats['matches_without_events'] = c.fetchone()[0]
        
        conn.close()
        return stats
    
    @staticmethod
    def get_seasons():
        """Get list of available seasons."""
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT DISTINCT season FROM matches WHERE season IS NOT NULL ORDER BY season DESC")
        seasons = [row[0] for row in c.fetchall()]
        conn.close()
        return seasons
    
    @staticmethod
    def get_all_matches(limit=100, offset=0, season=None, status=None, sort_by='date', sort_order='desc'):
        """Get matches with event counts (paginated, filtered, sorted)."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        # Build WHERE clause
        conditions = []
        params = []
        
        if season:
            conditions.append("m.season = ?")
            params.append(season)
        
        if status:
            conditions.append("m.status = ?")
            params.append(status)
        
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        
        # Validate sort column to prevent SQL injection
        valid_columns = {'date': 'm.date', 'home_team': 't1.name', 'away_team': 't2.name', 
                         'status': 'm.status', 'season': 'm.season', 'event_count': 'event_count'}
        sort_column = valid_columns.get(sort_by, 'm.date')
        order = 'DESC' if sort_order.lower() == 'desc' else 'ASC'
        
        query = f"""
            SELECT m.match_id, m.match_url_id, m.date, m.status, m.season, m.widget_url,
                   t1.name as home_team, t2.name as away_team,
                   m.result_home, m.result_away,
                   COALESCE(ec.event_count, 0) as event_count
            FROM matches m
            LEFT JOIN teams t1 ON m.home_team_id = t1.team_id
            LEFT JOIN teams t2 ON m.away_team_id = t2.team_id
            LEFT JOIN (
                SELECT match_id, COUNT(*) as event_count 
                FROM events 
                GROUP BY match_id
            ) ec ON ec.match_id = m.match_id
            {where_clause}
            ORDER BY {sort_column} {order}
            LIMIT ? OFFSET ?
        """
        
        params.extend([limit, offset])
        c.execute(query, params)
        
        matches = [dict(row) for row in c.fetchall()]
        conn.close()
        return matches
    
    @staticmethod
    def run_season_scrape(season='2025/2026', mode='update'):
        """Run the season scraper for a specific season.
        
        Args:
            season: Season to scrape (e.g., '2025/2026')
            mode: 'update' (default) or 'replace'
                  - 'update': Update existing matches, add new ones
                  - 'replace': Delete all matches from season first, then scrape
        """
        # If mode is 'replace', delete all matches from this season first
        if mode == 'replace':
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            
            # Get count before deletion
            c.execute("SELECT COUNT(*) FROM matches WHERE season = ?", (season,))
            count_before = c.fetchone()[0]
            
            # Delete matches (cascade will delete related data)
            c.execute("DELETE FROM matches WHERE season = ?", (season,))
            conn.commit()
            conn.close()
            
            print(f"Deleted {count_before} matches from season {season}")
        
        script_path = os.path.join(SCRAPERS_PATH, 'season_scraper.py')
        
        result = subprocess.run(
            ['python', script_path, '--season', season],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode != 0:
            raise Exception(f"Season scraper failed: {result.stderr}")
        
        return {'output': result.stdout, 'status': 'success', 'season': season, 'mode': mode}
    
    @staticmethod
    def run_teams_scrape(season='2025/2026'):
        """Run the teams scraper for a specific season (or all seasons)."""
        script_path = os.path.join(SCRAPERS_PATH, 'scrape_teams.py')
        
        args = ['python', script_path]
        if season == 'all':
            args.append('--all')
        else:
            args.extend(['--season', season])
        
        result = subprocess.run(
            args,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=300  # Increased timeout for all seasons
        )
        
        if result.returncode != 0:
            raise Exception(f"Teams scraper failed: {result.stderr}")
        
        return {'output': result.stdout, 'status': 'success', 'season': season}
    
    @staticmethod
    def run_match_scrape(external_match_id):
        """
        Run match scraper for specific match using Selenium.
        
        Args:
            external_match_id: The plusliga match ID (e.g., "1104544")
        """
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import bs4
        
        # Import scrape_widget for parsing
        import scrape_widget
        
        # Get match info from database
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("""
            SELECT match_id, widget_url, home_team_id, away_team_id, season, match_url_id 
            FROM matches WHERE match_url_id = ?
        """, (str(external_match_id),))
        row = c.fetchone()
        
        if not row:
            conn.close()
            raise Exception(f"Match with match_url_id {external_match_id} not found in database")
        
        internal_match_id = row['match_id']
        widget_url = row['widget_url']
        home_team_id = row['home_team_id']
        away_team_id = row['away_team_id']
        season = row['season']
        
        if not widget_url:
            conn.close()
            raise Exception(f"Match {external_match_id} has no widget_url. Run season scraper first to populate widget URLs.")
        
        # Setup Selenium driver
        options = webdriver.ChromeOptions()
        # Widget blocks headless Chrome, so we run visible but minimized
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        
        print(f"[DEBUG] Starting scrape for match {external_match_id}, widget_url: {widget_url}")
        
        # Check for local chromedriver
        bin_driver = os.path.join(BASE_DIR, 'bin', 'chromedriver.exe')
        if os.path.exists(bin_driver):
            service = Service(bin_driver)
        else:
            from webdriver_manager.chrome import ChromeDriverManager
            service = Service(ChromeDriverManager().install())
        
        driver = webdriver.Chrome(service=service, options=options)
        all_events = []
        all_lineups = []
        match_info = None
        events_count = 0
        lineups_count = 0
        
        try:
            driver.get(widget_url)
            wait = WebDriverWait(driver, 15)
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-tabs-new-play-by-play")))
            
            # Find set tabs - try multiple selectors
            tabs_container_selector = "vsw-tabs-new-play-by-play div.set-tabs div.switch"
            tab_item_selector = "div.switch-item"
            
            try:
                tabs_container = driver.find_element(By.CSS_SELECTOR, tabs_container_selector)
                tabs = tabs_container.find_elements(By.CSS_SELECTOR, tab_item_selector)
            except:
                # Try alternative selector
                tabs = driver.find_elements(By.CSS_SELECTOR, "vsw-tabs-new-play-by-play .switch-item")
            
            print(f"Found {len(tabs)} set tabs")  # Debug logging
            
            for i in range(len(tabs)):
                # Re-find tabs to avoid stale element
                try:
                    tabs_container = driver.find_element(By.CSS_SELECTOR, tabs_container_selector)
                    tabs = tabs_container.find_elements(By.CSS_SELECTOR, tab_item_selector)
                except:
                    tabs = driver.find_elements(By.CSS_SELECTOR, "vsw-tabs-new-play-by-play .switch-item")
                
                if i >= len(tabs):
                    print(f"Tab index {i} out of range, skipping")
                    break
                    
                tab = tabs[i]
                
                try:
                    label = tab.find_element(By.CSS_SELECTOR, "div.label").text
                except:
                    label = tab.text
                set_number = int(''.join(filter(str.isdigit, label))) if any(c.isdigit() for c in label) else i + 1
                print(f"Processing set {set_number} (tab {i+1}/{len(tabs)})")  # Debug
                
                # Click if not active
                if "active" not in tab.get_attribute("class"):
                    driver.execute_script("arguments[0].click();", tab)
                    time.sleep(1.5)  # Increased wait time
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-row-new-play-by-play")))
                else:
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "vsw-row-new-play-by-play")))
                
                # Parse HTML
                html = driver.page_source
                soup = bs4.BeautifulSoup(html, 'html.parser')
                
                try:
                    info, events = scrape_widget.parse_soup(soup, set_number=set_number)
                    
                    if info:
                        match_info = info
                    if events:
                        all_events.extend(events)
                        events_count += len(events)
                        print(f"Set {set_number}: {len(events)} events")
                    
                    # Extract lineups from court container (same session - no extra requests!)
                    if home_team_id and away_team_id:
                        lineups = extract_lineups_from_driver(
                            driver, By, set_number, internal_match_id, external_match_id,
                            home_team_id, away_team_id, season, conn
                        )
                        all_lineups.extend(lineups)
                        lineups_count += len(lineups)
                except Exception as e:
                    print(f"Error processing set {set_number}: {e}")
                    continue
                    
        finally:
            driver.quit()
        
        # Save to database
        if match_info and all_events:
            scrape_widget.save_to_db(match_info, all_events, match_id=internal_match_id)
            
            # Save lineups
            c = conn.cursor()
            for lineup in all_lineups:
                c.execute("""
                    INSERT INTO set_lineups (match_id, match_external_id, set_number, team_id, player_id, position, season)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    lineup['match_id'],
                    lineup['match_external_id'],
                    lineup['set_number'],
                    lineup['team_id'],
                    lineup['player_id'],
                    lineup['position'],
                    lineup['season']
                ))
            conn.commit()
            conn.close()
            
            return {
                'status': 'success', 
                'events_count': events_count,
                'lineups_count': lineups_count,
                'sets_scraped': len(set(e.get('set_number', 0) for e in all_events))
            }
        else:
            conn.close()
            raise Exception("No data extracted from widget")
    
    @staticmethod
    def run_widget_url_populate():
        """Run the widget URL population script (fast version with parallel processing)."""
        script_path = os.path.join(SCRAPERS_PATH, 'populate_widget_urls_fast.py')
        
        result = subprocess.run(
            ['python', script_path],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=300
        )
        
        if result.returncode != 0:
            raise Exception(f"Widget URL populate failed: {result.stderr}")
        
        # Parse output to count updates
        output = result.stdout
        updated = 0
        for line in output.split('\n'):
            if 'Updated' in line and 'matches' in line:
                try:
                    updated = int(line.split('Updated')[1].split()[0])
                except:
                    pass
        
        return {'output': result.stdout, 'status': 'success', 'updated_count': updated}
    
    @staticmethod
    def run_lineup_scrape():
        """Run the lineup scraper."""
        script_path = os.path.join(SCRAPERS_PATH, 'lineup_scraper.py')
        
        result = subprocess.run(
            ['python', script_path],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=600
        )
        
        if result.returncode != 0:
            raise Exception(f"Lineup scraper failed: {result.stderr}")
        
        return {'output': result.stdout, 'status': 'success'}
    
    @staticmethod
    def run_rotation_analysis():
        """Run the rotation analysis using server-chasing algorithm for all 2025/2026 matches."""
        import subprocess
        
        # Get all matches from 2025/2026 season
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
            SELECT match_id FROM matches 
            WHERE season = '2025/2026' 
            AND match_id IN (SELECT DISTINCT match_id FROM events)
            ORDER BY match_id
        """)
        match_ids = [row[0] for row in c.fetchall()]
        conn.close()
        
        if not match_ids:
            return {'output': 'No matches found for season 2025/2026', 'status': 'success'}
        
        script_path = os.path.join(BASE_DIR, 'scripts', 'analysis', 'generate_rotations_server_chasing.py')
        
        total = len(match_ids)
        success = 0
        failed = 0
        output_lines = []
        
        for i, match_id in enumerate(match_ids, 1):
            try:
                result = subprocess.run(
                    ['python', script_path, str(match_id)],
                    cwd=BASE_DIR,
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                
                if result.returncode == 0:
                    success += 1
                    output_lines.append(f"[{i}/{total}] Match {match_id}: OK")
                else:
                    failed += 1
                    output_lines.append(f"[{i}/{total}] Match {match_id}: FAILED - {result.stderr[:100]}")
            except Exception as e:
                failed += 1
                output_lines.append(f"[{i}/{total}] Match {match_id}: ERROR - {str(e)[:100]}")
        
        output = '\n'.join(output_lines)
        output += f"\n\nSummary: {success}/{total} matches processed successfully"
        
        return {'output': output, 'status': 'success', 'processed': total, 'success': success, 'failed': failed}

    @staticmethod
    def run_sequence_analysis(mode='new_matches'):
        """
        Run sequence analysis to populate/update sequence_occurrences table.
        
        Args:
            mode: Analysis mode - one of:
                  - 'new_matches': Analyze only matches without existing occurrences
                  - 'new_sequences': Analyze only sequences without any occurrences  
                  - 'replace': Clear all occurrences and rebuild from scratch
        
        Returns dict with:
            - status: 'success' or 'error'
            - total_occurrences: number of occurrences after analysis
            - occurrences_added: number of new occurrences added
            - mode: the mode used
        """
        # Import the analyzer
        from scripts.analysis import batch_sequence_analyzer
        
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            
            # Get count before
            c.execute("SELECT COUNT(*) FROM sequence_occurrences")
            before_count = c.fetchone()[0]
            conn.close()
            
            # Run analysis with mode parameter (new API)
            result = batch_sequence_analyzer.analyze_all_sequences(mode=mode, debug=False)
            
            # Get count after
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM sequence_occurrences")
            after_count = c.fetchone()[0]
            conn.close()
            
            return {
                'status': 'success',
                'mode': mode,
                'total_occurrences': after_count,
                'occurrences_added': result.get('occurrences_added', after_count - before_count),
                'sequences_analyzed': result.get('sequences_analyzed', 0),
                'message': f"Mode '{mode}': added {result.get('occurrences_added', 0)} occurrences, total {after_count}"
            }
            
        except Exception as e:
            return {
                'status': 'error',
                'mode': mode,
                'error': str(e)
            }

    @staticmethod
    def scrape_season_matches(season, mode='update'):
        """
        Scrape all matches in a season that have widget URLs.
        
        Args:
            season: Season to scrape (e.g., '2025/2026')
            mode: 'update' (default) or 'replace'
                  - 'update': Only scrape matches WITHOUT existing events
                  - 'replace': Delete all events/lineups for season matches first, then scrape all
        
        Returns dict with:
            - total_count: number of matches found
            - success_count: successful scrapes
            - error_count: failed scrapes
            - results: list of individual match results
        """
        import time
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        
        # Get matches with widget URLs for this season
        if mode == 'update':
            # Only get matches WITHOUT events
            c.execute("""
                SELECT m.match_url_id, m.match_id
                FROM matches m
                LEFT JOIN (SELECT DISTINCT match_id FROM events) e ON e.match_id = m.match_id
                WHERE m.season = ? 
                AND m.widget_url IS NOT NULL 
                AND m.widget_url != ''
                AND e.match_id IS NULL
                ORDER BY m.match_id DESC
            """, (season,))
        else:
            # Get ALL matches for replace mode
            c.execute("""
                SELECT match_url_id, match_id
                FROM matches 
                WHERE season = ? 
                AND widget_url IS NOT NULL 
                AND widget_url != ''
                ORDER BY match_id DESC
            """, (season,))
        
        matches = [(row['match_url_id'], row['match_id']) for row in c.fetchall()]
        
        # If mode is 'replace', delete all events and lineups for these matches
        if mode == 'replace':
            match_ids = [m[1] for m in matches]
            if match_ids:
                placeholders = ','.join(['?'] * len(match_ids))
                
                # Delete events
                c.execute(f"DELETE FROM events WHERE match_id IN ({placeholders})", match_ids)
                events_deleted = c.rowcount
                
                # Delete lineups
                c.execute(f"DELETE FROM set_lineups WHERE match_id IN ({placeholders})", match_ids)
                lineups_deleted = c.rowcount
                
                # Delete rotations
                c.execute(f"DELETE FROM simple_rotations WHERE match_id IN ({placeholders})", match_ids)
                rotations_deleted = c.rowcount
                
                conn.commit()
                print(f"Deleted {events_deleted} events, {lineups_deleted} lineups, {rotations_deleted} rotations")
        
        conn.close()
        
        total_count = len(matches)
        success_count = 0
        error_count = 0
        results = []
        
        for ext_id, _ in matches:
            try:
                result = ScraperService.run_match_scrape(ext_id)
                if result['status'] == 'success':
                    success_count += 1
                    results.append({
                        'match_id': ext_id,
                        'status': 'success',
                        'events': result['events_count'],
                        'lineups': result['lineups_count'],
                        'sets': result['sets_scraped']
                    })
                else:
                    error_count += 1
                    results.append({
                        'match_id': ext_id,
                        'status': 'failed',
                        'error': str(result)
                    })
            except Exception as e:
                error_count += 1
                results.append({
                    'match_id': ext_id,
                    'status': 'error',
                    'error': str(e)
                })
            
            # Small delay between matches to avoid overloading
            time.sleep(1)
        
        return {
            'total_count': total_count,
            'success_count': success_count,
            'error_count': error_count,
            'results': results,
            'mode': mode
        }


    @staticmethod
    def run_full_pipeline(season='2025/2026'):
        """
        Run the full scraping pipeline as a generator that yields progress updates.
        
        Yields JSON-formatted progress updates for SSE streaming.
        
        Steps:
        1. Scrape season (match list)
        2. Populate widget URLs
        3. Scrape lineups
        4. Analyze rotations
        """
        import json
        
        steps = [
            ('scrape_season', f'Scraping season {season}...', lambda: ScraperService.run_season_scrape(season)),
            ('populate_widget_urls', 'Populating widget URLs...', ScraperService.run_widget_url_populate),
            ('scrape_lineups', 'Scraping lineups...', ScraperService.run_lineup_scrape),
            ('analyze_rotations', 'Analyzing rotations...', ScraperService.run_rotation_analysis),
        ]
        
        total_steps = len(steps)
        completed_steps = []
        
        for i, (step_id, message, step_func) in enumerate(steps):
            progress = int((i / total_steps) * 100)
            
            # Yield "running" status
            yield json.dumps({
                'step': step_id,
                'step_number': i + 1,
                'total_steps': total_steps,
                'status': 'running',
                'message': message,
                'progress': progress,
                'completed_steps': completed_steps,
                'error': None
            }) + '\n'
            
            try:
                result = step_func()
                completed_steps.append({
                    'step': step_id,
                    'status': 'completed',
                    'result': result
                })
                
                # Yield "completed" status for this step
                yield json.dumps({
                    'step': step_id,
                    'step_number': i + 1,
                    'total_steps': total_steps,
                    'status': 'completed',
                    'message': f'{message} Done!',
                    'progress': int(((i + 1) / total_steps) * 100),
                    'completed_steps': completed_steps,
                    'error': None
                }) + '\n'
                
            except Exception as e:
                error_msg = str(e)
                completed_steps.append({
                    'step': step_id,
                    'status': 'failed',
                    'error': error_msg
                })
                
                # Yield "failed" status
                yield json.dumps({
                    'step': step_id,
                    'step_number': i + 1,
                    'total_steps': total_steps,
                    'status': 'failed',
                    'message': f'{message} Failed!',
                    'progress': int(((i + 1) / total_steps) * 100),
                    'completed_steps': completed_steps,
                    'error': error_msg
                }) + '\n'
                
                # Continue to next step even if one fails
        
        # Final completion message
        all_success = all(s.get('status') == 'completed' for s in completed_steps)
        yield json.dumps({
            'step': 'done',
            'step_number': total_steps,
            'total_steps': total_steps,
            'status': 'completed' if all_success else 'partial',
            'message': 'Pipeline completed!' if all_success else 'Pipeline completed with errors.',
            'progress': 100,
            'completed_steps': completed_steps,
            'error': None
        }) + '\n'

