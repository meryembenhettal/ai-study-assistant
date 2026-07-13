from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed, FileRequired
from wtforms import StringField, PasswordField, BooleanField, SubmitField, SelectField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
from app.models import Utilisateur, Matiere


class LoginForm(FlaskForm):
    email = StringField('Adresse Email', validators=[
        DataRequired(message="L'adresse email est requise."),
        Email(message="Veuillez entrer une adresse email valide.")
    ])
    mot_de_passe = PasswordField('Mot de passe', validators=[
        DataRequired(message="Le mot de passe est requis.")
    ])
    remember_me = BooleanField('Se souvenir de moi')
    submit = SubmitField('Se connecter')


class RegisterForm(FlaskForm):
    prenom = StringField('Prénom', validators=[
        DataRequired(message="Le prénom est requis."),
        Length(min=2, max=100, message="Le prénom doit contenir entre 2 et 100 caractères.")
    ])
    nom = StringField('Nom', validators=[
        DataRequired(message="Le nom est requis."),
        Length(min=2, max=100, message="Le nom doit contenir entre 2 et 100 caractères.")
    ])
    email = StringField('Adresse Email', validators=[
        DataRequired(message="L'adresse email est requise."),
        Email(message="Veuillez entrer une adresse email valide."),
        Length(max=120, message="L'adresse email est trop longue.")
    ])
    mot_de_passe = PasswordField('Mot de passe', validators=[
        DataRequired(message="Le mot de passe est requis."),
        Length(min=6, message="Le mot de passe doit contenir au moins 6 caractères.")
    ])
    confirm_password = PasswordField('Confirmer le mot de passe', validators=[
        DataRequired(message="Veuillez confirmer votre mot de passe."),
        EqualTo('mot_de_passe', message="Les mots de passe doivent correspondre.")
    ])
    submit = SubmitField("S'inscrire")

    def validate_email(self, email):
        user = Utilisateur.query.filter_by(email=email.data.lower()).first()
        if user:
            raise ValidationError("Cette adresse email est déjà enregistrée.")


class MatiereForm(FlaskForm):
    nom = StringField('Nom de la matière', validators=[
        DataRequired(message="Le nom de la matière est requis."),
        Length(max=100, message="Le nom doit faire moins de 100 caractères.")
    ])
    submit = SubmitField('Créer')

    def validate_nom(self, nom):
        matiere = Matiere.query.filter(Matiere.nom.ilike(nom.data)).first()
        if matiere:
            raise ValidationError("Cette matière existe déjà.")


class DocumentUploadForm(FlaskForm):
    titre = StringField('Titre du document', validators=[
        DataRequired(message="Le titre du document est requis."),
        Length(max=180, message="Le titre doit faire moins de 180 caractères.")
    ])
    fichier = FileField('Fichier PDF (uniquement)', validators=[
        FileRequired(message="Veuillez sélectionner un fichier PDF."),
        FileAllowed(['pdf'], 'Seuls les fichiers PDF (.pdf) sont acceptés.')
    ])
    matiere_id = SelectField('Matière associée', coerce=int, choices=[])
    submit = SubmitField('Importer le cours')
