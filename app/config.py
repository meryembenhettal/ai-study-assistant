import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Clé secrète Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-key-change-in-production')

    # Connexion base de données
    # Priorité 1 : URL directe (ex: DATABASE_URL dans .env)
    # Priorité 2 : variables AZURE_MYSQL_* séparées
    _db_url = os.environ.get('DATABASE_URL')
    _host = os.environ.get('AZURE_MYSQL_HOST')
    _user = os.environ.get('AZURE_MYSQL_USER')
    _password = os.environ.get('AZURE_MYSQL_PASSWORD', '')
    _db = os.environ.get('AZURE_MYSQL_DB')

    if _db_url:
        SQLALCHEMY_DATABASE_URI = _db_url
    elif _host and _user and _db:
        SQLALCHEMY_DATABASE_URI = f"mysql+pymysql://{_user}:{_password}@{_host}/{_db}?charset=utf8mb4"
    else:
        # Fallback SQLite local
        SQLALCHEMY_DATABASE_URI = 'sqlite:///ai_study_assistant.db'

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Sécurité uploads
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 Mo
    ALLOWED_EXTENSIONS = {'pdf'}

    # Dossier uploads local
    _upload_folder = os.environ.get('UPLOAD_FOLDER', 'uploads')
    UPLOAD_FOLDER = os.path.abspath(_upload_folder) if not os.path.isabs(_upload_folder) else _upload_folder

    # Azure Blob Storage (optionnel)
    AZURE_STORAGE_CONNECTION_STRING = os.environ.get('AZURE_STORAGE_CONNECTION_STRING')
    AZURE_STORAGE_CONTAINER_NAME = os.environ.get('AZURE_STORAGE_CONTAINER', 'documents')
