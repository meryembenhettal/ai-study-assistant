from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models import Utilisateur
from app.routes.forms import LoginForm, RegisterForm

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    form = RegisterForm()
    if form.validate_on_submit():
        # Le premier utilisateur enregistré devient ADMIN
        is_first_user = Utilisateur.query.count() == 0
        role = 'ADMIN' if is_first_user else 'USER'

        user = Utilisateur(
            prenom=form.prenom.data.strip(),
            nom=form.nom.data.strip(),
            email=form.email.data.strip().lower(),
            role=role,
            statut='ACTIVE'
        )
        user.set_password(form.mot_de_passe.data)

        db.session.add(user)
        db.session.commit()

        if is_first_user:
            flash("Compte Administrateur créé avec succès ! Vous pouvez vous connecter.", "success")
        else:
            flash("Votre compte a été créé avec succès ! Vous pouvez vous connecter.", "success")

        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form=form)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('main.dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        user = Utilisateur.query.filter_by(email=form.email.data.strip().lower()).first()

        if user and user.check_password(form.mot_de_passe.data):
            if user.statut == 'BLOCKED':
                flash("Votre compte a été bloqué par un administrateur. Contactez le support.", "danger")
                return render_template('auth/login.html', form=form)

            login_user(user, remember=form.remember_me.data)
            flash(f"Ravi de vous revoir, {user.prenom} !", "success")

            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            if user.is_admin:
                return redirect(url_for('admin.dashboard'))
            return redirect(url_for('main.dashboard'))
        else:
            flash("Adresse email ou mot de passe incorrect.", "danger")

    return render_template('auth/login.html', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Vous avez été déconnecté avec succès.", "info")
    return redirect(url_for('auth.login'))
