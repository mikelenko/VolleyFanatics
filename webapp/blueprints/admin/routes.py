"""
Admin routes for VolleyFanatics.
"""
import json
from datetime import datetime
from flask import render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from webapp.blueprints.admin import admin_bp
from webapp.extensions import db
from webapp.models import AdminUser, ScrapeJob
from webapp.services.scraper_service import ScraperService


@admin_bp.route('/')
@login_required
def dashboard():
    """Admin dashboard with DB stats."""
    stats = ScraperService.get_db_stats()
    recent_jobs = ScrapeJob.query.order_by(ScrapeJob.created_at.desc()).limit(10).all()
    return render_template('admin/dashboard.html', stats=stats, jobs=recent_jobs)


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page."""
    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user is None or not user.check_password(password):
            flash('Invalid username or password', 'error')
            return redirect(url_for('admin.login'))
        
        login_user(user)
        return redirect(url_for('admin.dashboard'))
    
    return render_template('admin/login.html')


@admin_bp.route('/logout')
@login_required
def logout():
    """Logout admin user."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('admin.login'))


@admin_bp.route('/scrape/season', methods=['POST'])
@login_required
def scrape_season():
    """Trigger season scraping AND widget URL population."""
    season = request.form.get('season', '2025/2026')
    mode = request.form.get('mode', 'update')  # 'update' or 'replace'
    
    job = ScrapeJob(
        job_type='season',
        target_id=f"{season} ({mode})",
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        # Step 1: Scrape season (match list)
        result1 = ScraperService.run_season_scrape(season, mode=mode)
        
        # Step 2: Populate widget URLs
        result2 = ScraperService.run_widget_url_populate()
        
        job.status = 'completed'
        job.result = json.dumps({
            'season_scrape': result1,
            'widget_urls': result2
        })
        mode_text = 'replaced' if mode == 'replace' else 'updated'
        flash(f'Season {season} {mode_text} + widget URLs populated', 'success')
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
        flash(f'Scrape failed: {str(e)}', 'error')
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/scrape/teams', methods=['POST'])
@login_required
def scrape_teams():
    """Trigger teams scraping from statsTeams page."""
    season = request.form.get('season', '2025/2026')
    
    job = ScrapeJob(
        job_type='teams',
        target_id=season,
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_teams_scrape(season)
        job.status = 'completed'
        job.result = json.dumps(result)
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash(f'Teams scrape {job.status}: {job.result or job.error_message}', 
          'success' if job.status == 'completed' else 'error')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/scrape/match', methods=['POST'])
@login_required
def scrape_match():
    """Trigger match scraping."""
    match_id = request.form.get('match_id')
    
    if not match_id:
        flash('Match ID required', 'error')
        return redirect(url_for('admin.dashboard'))
    
    job = ScrapeJob(
        job_type='match',
        target_id=match_id,
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_match_scrape(match_id)
        job.status = 'completed'
        job.result = json.dumps(result)
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash(f'Match scrape {job.status}', 'success' if job.status == 'completed' else 'error')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/matches')
@login_required
def matches():
    """List matches with filtering and sorting."""
    # Get filter parameters
    season = request.args.get('season', '')
    status = request.args.get('status', '')
    sort_by = request.args.get('sort', 'date')
    sort_order = request.args.get('order', 'desc')
    
    # Get available seasons for filter dropdown
    seasons = ScraperService.get_seasons()
    
    matches_data = ScraperService.get_all_matches(
        limit=200, 
        season=season if season else None,
        status=status if status else None,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return render_template('admin/matches.html', 
                           matches=matches_data, 
                           seasons=seasons,
                           current_season=season,
                           current_status=status,
                           sort_by=sort_by,
                           sort_order=sort_order)


@admin_bp.route('/jobs')
@login_required
def jobs():
    """List all scraping jobs."""
    all_jobs = ScrapeJob.query.order_by(ScrapeJob.created_at.desc()).all()
    return render_template('admin/jobs.html', jobs=all_jobs)


@admin_bp.route('/scrape/widget-urls', methods=['POST'])
@login_required
def populate_widget_urls():
    """Populate widget URLs for matches that don't have them."""
    job = ScrapeJob(
        job_type='widget_urls',
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_widget_url_populate()
        job.status = 'completed'
        job.result = json.dumps(result)
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash(f'Widget URLs {job.status}', 'success' if job.status == 'completed' else 'error')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/scrape/lineups', methods=['POST'])
@login_required
def scrape_lineups():
    """Scrape lineups for matches."""
    job = ScrapeJob(
        job_type='lineups',
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_lineup_scrape()
        job.status = 'completed'
        job.result = json.dumps(result)
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash(f'Lineup scrape {job.status}', 'success' if job.status == 'completed' else 'error')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/analyze/rotations', methods=['POST'])
@login_required
def analyze_rotations():
    """Run rotation analysis to generate simple_rotations."""
    job = ScrapeJob(
        job_type='rotations',
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_rotation_analysis()
        job.status = 'completed'
        job.result = json.dumps(result)
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    flash(f'Rotation analysis {job.status}', 'success' if job.status == 'completed' else 'error')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/analyze/sequences', methods=['POST'])
@login_required
def analyze_sequences():
    """Run sequence analysis to update/rebuild sequence_occurrences table."""
    mode = request.form.get('mode', 'update')  # 'update' or 'replace'
    
    job = ScrapeJob(
        job_type='sequences',
        target_id=f"mode={mode}",
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.run_sequence_analysis(mode=mode)
        if result.get('status') == 'success':
            job.status = 'completed'
            job.result = json.dumps(result)
            flash(f"Sequence analysis completed: {result.get('total_occurrences', 0)} occurrences", 'success')
        else:
            job.status = 'failed'
            job.error_message = result.get('error', 'Unknown error')
            flash(f"Sequence analysis failed: {result.get('error')}", 'error')
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
        flash(f'Sequence analysis failed: {str(e)}', 'error')
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/scrape/season-matches', methods=['POST'])
@login_required
def scrape_season_matches():
    """Scrape all matches in a season that have widget URLs."""
    season = request.form.get('season', '2025/2026')
    mode = request.form.get('mode', 'update')  # 'update' or 'replace'
    
    job = ScrapeJob(
        job_type='season_matches',
        target_id=f"{season} ({mode})",
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    
    try:
        result = ScraperService.scrape_season_matches(season, mode=mode)
        job.status = 'completed'
        job.result = json.dumps(result)
        mode_text = 'replaced' if mode == 'replace' else 'updated'
        flash(f"Season {season}: {result['success_count']}/{result['total_count']} matches {mode_text} successfully", 
              'success' if result['error_count'] == 0 else 'warning')
    except Exception as e:
        job.status = 'failed'
        job.error_message = str(e)
        flash(f'Season scrape failed: {str(e)}', 'error')
    
    job.completed_at = datetime.utcnow()
    db.session.commit()
    
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/pipeline/run', methods=['POST'])
@login_required
def run_pipeline():
    """
    Run the full scraping pipeline with SSE progress updates.
    
    Returns a Server-Sent Events stream with progress updates.
    """
    from flask import Response
    
    season = request.form.get('season', '2025/2026')
    
    # Create a job to track the pipeline
    job = ScrapeJob(
        job_type='pipeline',
        target_id=season,
        status='running',
        started_at=datetime.utcnow(),
        created_by=current_user.id
    )
    db.session.add(job)
    db.session.commit()
    job_id = job.id
    
    def generate():
        """Generator function for SSE stream."""
        try:
            for update in ScraperService.run_full_pipeline(season):
                # Format as SSE data
                yield f"data: {update}\n\n"
            
            # Update job status on completion
            with current_app.app_context():
                job_record = db.session.get(ScrapeJob, job_id)
                if job_record:
                    job_record.status = 'completed'
                    job_record.completed_at = datetime.utcnow()
                    db.session.commit()
                    
        except Exception as e:
            error_data = json.dumps({
                'step': 'error',
                'status': 'failed',
                'message': str(e),
                'progress': 0,
                'error': str(e)
            })
            yield f"data: {error_data}\n\n"
            
            # Update job status on error
            with current_app.app_context():
                job_record = db.session.get(ScrapeJob, job_id)
                if job_record:
                    job_record.status = 'failed'
                    job_record.error_message = str(e)
                    job_record.completed_at = datetime.utcnow()
                    db.session.commit()
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # Disable nginx buffering
        }
    )

