"""
Application factory and configuration
"""
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import os

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()

def create_app(config_name=None):
    """Application factory pattern"""
    app = Flask(__name__)
    
    # Load configuration
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'default')
    
    from config import config
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    
    # Import models to register them with SQLAlchemy
    from app.models import models
    
    # Register blueprints
    from app.controllers.main import bp as main_bp
    from app.controllers.deferral import bp as deferral_bp
    from app.controllers.admin import bp as admin_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(deferral_bp, url_prefix='/deferrals')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # Create upload directory
    upload_dir = os.path.join(app.instance_path, app.config['UPLOAD_FOLDER'])
    os.makedirs(upload_dir, exist_ok=True)
    
    return app
