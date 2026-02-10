"""
Database models for VolleyFanatics webapp.
"""
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from webapp.extensions import db, login_manager


class AdminUser(UserMixin, db.Model):
    """Admin user for authentication."""
    __tablename__ = 'admin_users'
    
    id = db.Column('admin_user_id', db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class ScrapeJob(db.Model):
    """Track scraping jobs."""
    __tablename__ = 'scrape_jobs'
    
    id = db.Column(db.Integer, primary_key=True)
    job_type = db.Column(db.String(50), nullable=False)  # 'season', 'match', 'player'
    target_id = db.Column(db.String(100))  # match_id, season_id, etc.
    status = db.Column(db.String(20), default='pending')  # pending, running, completed, failed
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    result = db.Column(db.Text)  # JSON with details
    error_message = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('admin_users.admin_user_id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    creator = db.relationship('AdminUser', backref='jobs')


@login_manager.user_loader
def load_user(user_id):
    return AdminUser.query.get(int(user_id))
