"""
Script utilitaire pour créer un compte administrateur initial.
Usage : python scripts/create_admin.py
"""
import sys
import os

# Ajouter le dossier parent au chemin Python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models import Utilisateur

app = create_app()

with app.app_context():
    # Créer toutes les tables si elles n'existent pas encore
    db.create_all()

    # Vérifier s'il existe déjà un admin
    existing_admin = Utilisateur.query.filter_by(role='ADMIN').first()
    if existing_admin:
        print(f"[INFO] Un compte admin existe déjà : {existing_admin.prenom} {existing_admin.nom} ({existing_admin.email})")
    else:
        admin = Utilisateur(
            prenom='Super',
            nom='Admin',
            email='admin@aistudy.fr',
            role='ADMIN',
            statut='ACTIVE'
        )
        admin.set_password('Admin1234!')
        db.session.add(admin)
        db.session.commit()
        print("[OK] Compte administrateur cree avec succes !")
        print("   Email    : admin@aistudy.fr")
        print("   Password : Admin1234!")
        print("   Connectez-vous sur http://127.0.0.1:5000/auth/login")
