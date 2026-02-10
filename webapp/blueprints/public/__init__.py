"""Public Blueprint (placeholder for future fan portal)."""
from flask import Blueprint, redirect, url_for

public_bp = Blueprint('public', __name__)

@public_bp.route('/')
def index():
    """Redirect to admin for now."""
    return redirect(url_for('admin.dashboard'))
