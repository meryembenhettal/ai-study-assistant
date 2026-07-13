import os
from flask import Flask
from app.config import Config
from app.extensions import db, login_manager, csrf

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    # Initialiser les extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    
    # S'assurer que le dossier uploads existe localement
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
        
    # Importer les modèles pour qu'ils soient connus d'SQLAlchemy lors du create_all
    from app import models
    
    # Enregistrer les Blueprints
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.admin import admin_bp
    from app.routes.ai import ai_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(ai_bp)
    
    # Création des tables de la base de données (utile pour SQLite ou lors de l'initialisation de MySQL)
    with app.app_context():
        db.create_all()
        
    return app
