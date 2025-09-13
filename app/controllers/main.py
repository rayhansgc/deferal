"""
Main controller for dashboard and general routes
"""
from flask import Blueprint, render_template, session, redirect, url_for, request, jsonify
from app.services.deferral_service import DeferralService
from app.repositories.deferral_repository import DeferralRepository
from app.models.models import User
from app import db

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    """Dashboard home page"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))

    deferral_service = DeferralService()

    # Get dashboard statistics
    stats = deferral_service.get_dashboard_stats(session.get('user_id'))

    # Get recent deferrals
    recent_deferrals = deferral_service.get_recent_deferrals(
        session.get('user_id'), limit=10)

    # Get aging analysis
    aging_data = deferral_service.get_aging_analysis(session.get('user_id'))

    return render_template('dashboard.html',
                           stats=stats,
                           recent_deferrals=recent_deferrals,
                           aging_data=aging_data)


@bp.route('/login', methods=['GET', 'POST'])
def login():
    """User authentication with username and password"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            return render_template('login.html',
                                   error='Username and password are required')

        # Authenticate user
        user = User.query.filter_by(username=username).first()
        if user and user.is_active and user.check_password(password):
            # Clear any existing session data before setting new session
            session.clear()
            session['user_id'] = user.id
            session['user_name'] = user.full_name
            session['user_role'] = (user.role).upper()
            session['branch_code'] = user.branch_code
            session['employee_id'] = user.employee_id
            return redirect(url_for('main.index'))
        else:
            return render_template(
                'login.html', error='Invalid credentials or inactive account')

    return render_template('login.html')


@bp.route('/logout')
def logout():
    """Logout user"""
    session.clear()
    return redirect(url_for('main.login'))


@bp.route('/api/dashboard/chart-data')
def dashboard_chart_data():
    """API endpoint for dashboard chart data"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    deferral_service = DeferralService()

    # Get chart data
    status_chart = deferral_service.get_status_distribution(
        session.get('user_id'))
    aging_chart = deferral_service.get_aging_distribution(
        session.get('user_id'))
    trend_chart = deferral_service.get_trend_data(session.get('user_id'))

    return jsonify({
        'status_chart': status_chart,
        'aging_chart': aging_chart,
        'trend_chart': trend_chart
    })


@bp.route('/profile')
def profile():
    """User profile page"""
    if 'user_id' not in session:
        return redirect(url_for('main.login'))

    user = User.query.get(session['user_id'])
    return render_template('profile.html', user=user)


# Initialize demo data if needed
@bp.route('/init-demo-data')
def init_demo_data():
    """Initialize demo data for testing"""
    from app.services.deferral_service import DeferralService
    deferral_service = DeferralService()
    deferral_service.initialize_demo_data()
    return jsonify({'message': 'Demo data initialized'})
