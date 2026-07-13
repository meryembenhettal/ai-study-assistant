from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Utilisateur, Matiere, Document, Quiz, Conversation
from app.routes.forms import MatiereForm

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _require_admin():
    """Helper : lève 403 si l'utilisateur n'est pas admin."""
    if not current_user.is_authenticated or not current_user.is_admin:
        abort(403)


@admin_bp.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_admin:
        flash("Accès refusé. Cette zone est réservée aux administrateurs.", "danger")
        return redirect(url_for('main.dashboard'))

    # Statistiques globales
    user_count = Utilisateur.query.count()
    doc_count = Document.query.count()
    quiz_count = Quiz.query.count()
    conv_count = Conversation.query.count()
    matiere_count = Matiere.query.count()

    # Listes pour l'interface admin
    users = Utilisateur.query.order_by(Utilisateur.date_inscription.desc()).all()
    matieres = Matiere.query.order_by(Matiere.nom).all()
    documents = Document.query.order_by(Document.date_upload.desc()).all()

    matiere_form = MatiereForm()

    return render_template(
        'admin/dashboard.html',
        user_count=user_count,
        doc_count=doc_count,
        quiz_count=quiz_count,
        conv_count=conv_count,
        matiere_count=matiere_count,
        users=users,
        matieres=matieres,
        documents=documents,
        matiere_form=matiere_form
    )


# ─── Gestion des utilisateurs ─────────────────────────────────────────────────

@admin_bp.route('/user/<int:user_id>/block', methods=['POST'])
@login_required
def block_user(user_id):
    _require_admin()
    user = Utilisateur.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("Vous ne pouvez pas vous bloquer vous-même.", "warning")
        return redirect(url_for('admin.dashboard'))
    user.statut = 'BLOCKED'
    db.session.commit()
    flash(f"L'utilisateur {user.prenom} {user.nom} a été bloqué.", "success")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/user/<int:user_id>/reactivate', methods=['POST'])
@login_required
def reactivate_user(user_id):
    _require_admin()
    user = Utilisateur.query.get_or_404(user_id)
    user.statut = 'ACTIVE'
    db.session.commit()
    flash(f"L'utilisateur {user.prenom} {user.nom} a été réactivé.", "success")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    _require_admin()
    user = Utilisateur.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("Vous ne pouvez pas vous supprimer vous-même.", "warning")
        return redirect(url_for('admin.dashboard'))
    nom_complet = f"{user.prenom} {user.nom}"
    db.session.delete(user)
    db.session.commit()
    flash(f"L'utilisateur {nom_complet} a été définitivement supprimé.", "success")
    return redirect(url_for('admin.dashboard'))


# ─── Gestion des matières ─────────────────────────────────────────────────────

@admin_bp.route('/matiere/add', methods=['POST'])
@login_required
def add_matiere():
    _require_admin()
    form = MatiereForm()
    if form.validate_on_submit():
        matiere = Matiere(nom=form.nom.data.strip())
        db.session.add(matiere)
        db.session.commit()
        flash(f"La matière '{matiere.nom}' a été créée.", "success")
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"Erreur : {error}", "danger")
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/matiere/<int:matiere_id>/delete', methods=['POST'])
@login_required
def delete_matiere(matiere_id):
    _require_admin()
    matiere = Matiere.query.get_or_404(matiere_id)
    nom = matiere.nom
    db.session.delete(matiere)
    db.session.commit()
    flash(f"La matière '{nom}' a été supprimée.", "success")
    return redirect(url_for('admin.dashboard'))
