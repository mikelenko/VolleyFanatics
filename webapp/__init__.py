"""
VolleyFanatics Webapp
Flask Application Factory
"""
import os
from flask import Flask

def create_app(config_name=None):
    """Application factory pattern."""
    app = Flask(__name__, 
                template_folder='templates',
                static_folder='static')
    
    # Load config
    if config_name is None:
        config_name = os.environ.get('FLASK_CONFIG', 'development')
    
    from webapp.config import config
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    from webapp.extensions import db, login_manager
    db.init_app(app)
    login_manager.init_app(app)
    
    # Register blueprints
    from webapp.blueprints.admin import admin_bp
    from webapp.blueprints.public import public_bp
    
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(public_bp, url_prefix='/')
    
    # Create tables
    with app.app_context():
        db.create_all()
    
    return app
