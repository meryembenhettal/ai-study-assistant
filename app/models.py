from datetime import datetime
import json
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db, login_manager


@login_manager.user_loader
def load_user(user_id):
    return Utilisateur.query.get(int(user_id))


# ─────────────────────────────────────────────
# TABLE : utilisateur
# ─────────────────────────────────────────────
class Utilisateur(UserMixin, db.Model):
    __tablename__ = 'utilisateur'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    mot_de_passe = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), default='USER')      # 'USER' ou 'ADMIN'
    statut = db.Column(db.String(10), default='ACTIVE')  # 'ACTIVE' ou 'BLOCKED'
    date_inscription = db.Column(db.DateTime, default=datetime.utcnow)

    # Relations
    documents = db.relationship('Document', backref='proprietaire', lazy=True, cascade='all, delete-orphan')
    conversations = db.relationship('Conversation', backref='utilisateur', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.mot_de_passe = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.mot_de_passe, password)

    @property
    def username(self):
        """Propriété de compatibilité pour les templates."""
        return f"{self.prenom} {self.nom}"

    @property
    def is_admin(self):
        return self.role == 'ADMIN'

    @property
    def is_active(self):
        return self.statut == 'ACTIVE'

    @property
    def is_blocked(self):
        return self.statut == 'BLOCKED'


# ─────────────────────────────────────────────
# TABLE : matiere
# ─────────────────────────────────────────────
class Matiere(db.Model):
    __tablename__ = 'matiere'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=True)

    # Relations
    documents = db.relationship('Document', backref='matiere', lazy=True)


# ─────────────────────────────────────────────
# TABLE : document
# ─────────────────────────────────────────────
class Document(db.Model):
    __tablename__ = 'document'

    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(180), nullable=False)
    nom_fichier = db.Column(db.String(255), nullable=False)
    chemin_fichier = db.Column(db.String(500), nullable=True)
    blob_url = db.Column(db.String(500), nullable=True)
    texte_extrait = db.Column(db.Text, nullable=True)      # Texte brut extrait du PDF
    texte_nettoye = db.Column(db.Text, nullable=True)      # Texte nettoyé pour l'IA
    date_upload = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('utilisateur.id', ondelete='CASCADE'), nullable=False)
    matiere_id = db.Column(db.Integer, db.ForeignKey('matiere.id', ondelete='SET NULL'), nullable=True)

    # Relations
    resumes = db.relationship('Resume', backref='document', lazy=True, cascade='all, delete-orphan')
    quizzes = db.relationship('Quiz', backref='document', lazy=True, cascade='all, delete-orphan')
    conversations = db.relationship('Conversation', backref='document', lazy=True, cascade='all, delete-orphan')

    @property
    def file_path(self):
        """Retourne l'URL blob si disponible, sinon le chemin local."""
        return self.blob_url or self.chemin_fichier


# ─────────────────────────────────────────────
# TABLE : conversation  (Chat avec le document)
# ─────────────────────────────────────────────
class Conversation(db.Model):
    __tablename__ = 'conversation'

    id = db.Column(db.Integer, primary_key=True)
    question = db.Column(db.Text, nullable=False)
    reponse = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('utilisateur.id', ondelete='CASCADE'), nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('document.id', ondelete='CASCADE'), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────
# TABLE : resume
# ─────────────────────────────────────────────
class Resume(db.Model):
    __tablename__ = 'resume'

    id = db.Column(db.Integer, primary_key=True)
    contenu = db.Column(db.Text, nullable=False)
    document_id = db.Column(db.Integer, db.ForeignKey('document.id', ondelete='CASCADE'), nullable=False)


# ─────────────────────────────────────────────
# TABLE : quiz
# ─────────────────────────────────────────────
class Quiz(db.Model):
    __tablename__ = 'quiz'

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('document.id', ondelete='CASCADE'), nullable=False)
    titre = db.Column(db.String(255), nullable=False)
    score = db.Column(db.Integer, nullable=True)
    pourcentage = db.Column(db.Float, nullable=True)
    date_generation = db.Column(db.DateTime, default=datetime.utcnow)

    # Relations
    questions = db.relationship('QuizQuestion', backref='quiz', lazy=True, cascade='all, delete-orphan')


# ─────────────────────────────────────────────
# TABLE : quiz_question
# ─────────────────────────────────────────────
class QuizQuestion(db.Model):
    __tablename__ = 'quiz_question'

    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id', ondelete='CASCADE'), nullable=False)
    question_texte = db.Column(db.Text, nullable=False)
    type_question = db.Column(db.String(50), nullable=False)
    # 'MCQ', 'TF', 'YN', 'FILL', 'SHORT', 'MATCH'

    _options = db.Column('options', db.Text, nullable=True)  # JSON
    bonne_reponse = db.Column(db.Text, nullable=False)
    explication = db.Column(db.Text, nullable=True)

    reponse_utilisateur = db.Column(db.Text, nullable=True)
    est_correcte = db.Column(db.Boolean, nullable=True)

    @property
    def options(self):
        if self._options:
            try:
                return json.loads(self._options)
            except Exception:
                return []
        return []

    @options.setter
    def options(self, value):
        self._options = json.dumps(value, ensure_ascii=False)
