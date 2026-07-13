from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, abort
from flask_login import current_user, login_required
from app.extensions import db
from app.models import Utilisateur, Matiere, Document, Resume, Quiz, QuizQuestion, Conversation
from app.routes.forms import MatiereForm, DocumentUploadForm
from app.services import PDFExtractorService, StorageService, AIService
from werkzeug.utils import secure_filename
import os
import uuid
import re
import fitz
from collections import Counter

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))


@main_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for('admin.dashboard'))

    doc_count    = Document.query.filter_by(user_id=current_user.id).count()
    resume_count = Resume.query.join(Document).filter(Document.user_id == current_user.id).count()
    quiz_count   = Quiz.query.join(Document).filter(Document.user_id == current_user.id).count()
    conv_count   = Conversation.query.filter_by(user_id=current_user.id).count()

    quizzes  = Quiz.query.join(Document).filter(
        Document.user_id == current_user.id, Quiz.pourcentage != None
    ).all()
    avg_score = sum(q.pourcentage for q in quizzes) / len(quizzes) if quizzes else 0.0

    recent_documents = (
        Document.query
        .filter_by(user_id=current_user.id)
        .order_by(Document.date_upload.desc())
        .limit(5).all()
    )

    matiere_form = MatiereForm()
    upload_form  = DocumentUploadForm()
    upload_form.matiere_id.choices = (
        [(0, '-- Choisir une matière (Optionnel) --')]
        + [(m.id, m.nom) for m in Matiere.query.order_by(Matiere.nom).all()]
    )

    return render_template(
        'user/dashboard.html',
        doc_count=doc_count,
        resume_count=resume_count,
        quiz_count=quiz_count,
        conv_count=conv_count,
        avg_score=round(avg_score, 1),
        recent_documents=recent_documents,
        matiere_form=matiere_form,
        upload_form=upload_form
    )


# ─── Matières ─────────────────────────────────────────────────────────────────

@main_bp.route('/matiere/add', methods=['POST'])
@login_required
def add_matiere():
    form = MatiereForm()
    if form.validate_on_submit():
        matiere = Matiere(nom=form.nom.data.strip())
        db.session.add(matiere)
        db.session.commit()
        flash(f"La matière '{matiere.nom}' a été ajoutée avec succès !", "success")
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"Matière non ajoutée : {error}", "danger")
    return redirect(request.referrer or url_for('main.dashboard'))


# ─── Documents ────────────────────────────────────────────────────────────────

@main_bp.route('/document/upload', methods=['POST'])
@login_required
def upload_document():
    form = DocumentUploadForm()
    form.matiere_id.choices = (
        [(0, '-- Choisir une matière (Optionnel) --')]
        + [(m.id, m.nom) for m in Matiere.query.order_by(Matiere.nom).all()]
    )

    if form.validate_on_submit():
        file             = form.fichier.data
        original_filename = secure_filename(file.filename)
        unique_filename  = f"{uuid.uuid4().hex}_{original_filename}"
        matiere_id       = form.matiere_id.data if form.matiere_id.data != 0 else None

        try:
            # ── 1. Sauvegarde fichier (local ou Azure Blob) ──────────────
            file_path = StorageService.save_file(file, unique_filename, current_app.config)

            # ── 2. Extraction du texte PDF en mémoire ───────────────────
            file.seek(0)
            file_bytes = file.read()
            doc_fitz   = fitz.open(stream=file_bytes, filetype="pdf")
            raw_pages  = [page.get_text("blocks") for page in doc_fitz]

            # Détecter en-têtes / pieds de page récurrents
            first_lines, last_lines = [], []
            for page_blocks in raw_pages:
                text_blocks = [b for b in page_blocks if b[6] == 0]
                if text_blocks:
                    text_blocks.sort(key=lambda x: x[1])
                    first_lines.append(text_blocks[0][4].strip().lower())
                    last_lines.append(text_blocks[-1][4].strip().lower())

            header_candidates = {l for l, c in Counter(first_lines).items() if c > 1 and len(l) > 2}
            footer_candidates = {l for l, c in Counter(last_lines).items() if c > 1 and len(l) > 2}

            cleaned_paragraphs = []
            for page_blocks in raw_pages:
                text_blocks = sorted([b for b in page_blocks if b[6] == 0], key=lambda x: (x[1], x[0]))
                for block in text_blocks:
                    text = block[4].strip()
                    if not text:
                        continue
                    tl = text.lower()
                    if re.match(r'^\d+$', text) or re.match(r'^page\s+\d+$', tl) or re.match(r'^\d+\s*/\s*\d+$', text):
                        continue
                    if tl in header_candidates or tl in footer_candidates:
                        continue
                    cleaned = re.sub(r'\s+', ' ', text).strip()
                    if len(cleaned) > 5:
                        cleaned_paragraphs.append(cleaned)

            raw_text     = "\n".join(" ".join(b[4] for b in pb if b[6] == 0) for pb in raw_pages)
            cleaned_text = "\n\n".join(cleaned_paragraphs)

            # ── 3. Créer l'enregistrement Document ───────────────────────
            blob_url   = file_path if file_path.startswith("http") else None
            local_path = None if file_path.startswith("http") else file_path

            document = Document(
                titre=form.titre.data.strip(),
                nom_fichier=original_filename,
                chemin_fichier=local_path,
                blob_url=blob_url,
                texte_extrait=raw_text,
                texte_nettoye=cleaned_text,
                user_id=current_user.id,
                matiere_id=matiere_id
            )
            db.session.add(document)
            db.session.flush()  # Obtenir l'ID avant commit

            # ── 4. Génération automatique du Résumé IA ───────────────────
            texte_ia      = cleaned_text if len(cleaned_text.strip()) > 50 else raw_text
            resume_genere = False
            quiz_genere   = False

            if len(texte_ia.strip()) > 50:
                try:
                    contenu_resume = AIService.generate_summary(texte_ia, num_sentences=6)
                    resume = Resume(document_id=document.id, contenu=contenu_resume)
                    db.session.add(resume)
                    resume_genere = True
                except Exception as e_resume:
                    print(f"[WARN] Résumé auto échoué : {e_resume}")

            # ── 5. Génération automatique du QCM ─────────────────────────
            if len(texte_ia.strip()) > 100:
                try:
                    questions_data = AIService.generate_quiz(texte_ia)
                    if questions_data:
                        quiz = Quiz(
                            document_id=document.id,
                            titre=f"QCM - {form.titre.data.strip()}"
                        )
                        db.session.add(quiz)
                        db.session.flush()
                        for q in questions_data:
                            qq = QuizQuestion(
                                quiz_id=quiz.id,
                                question_texte=q["question_text"],
                                type_question=q["question_type"],
                                bonne_reponse=q["correct_answer"],
                                explication=q.get("explanation", "")
                            )
                            qq.options = q.get("options", [])
                            db.session.add(qq)
                        quiz_genere = True
                except Exception as e_quiz:
                    print(f"[WARN] QCM auto échoué : {e_quiz}")

            db.session.commit()

            # Message flash résumant tout ce qui a été généré
            extras = []
            if resume_genere: extras.append("résumé IA")
            if quiz_genere:   extras.append("QCM de révision")
            extra_msg = f" + {' & '.join(extras)} générés automatiquement !" if extras else " avec succès !"
            flash(f"'{document.titre}' importé{extra_msg}", "success")
            return redirect(url_for('main.view_document', doc_id=document.id))

        except Exception as e:
            db.session.rollback()
            flash(f"Erreur lors du traitement du fichier PDF : {str(e)}", "danger")
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"Import échoué : {error}", "danger")

    return redirect(url_for('main.dashboard'))


@main_bp.route('/documents')
@login_required
def documents():
    query = request.args.get('search', '').strip()
    if query:
        documents_list = (
            Document.query
            .join(Matiere, isouter=True)
            .filter(
                Document.user_id == current_user.id,
                (Document.titre.ilike(f"%{query}%")) | (Matiere.nom.ilike(f"%{query}%"))
            )
            .order_by(Document.date_upload.desc()).all()
        )
    else:
        documents_list = (
            Document.query
            .filter_by(user_id=current_user.id)
            .order_by(Document.date_upload.desc()).all()
        )
    return render_template('user/documents.html', documents=documents_list, search_query=query)


@main_bp.route('/document/<int:doc_id>')
@login_required
def view_document(doc_id):
    document  = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()
    historique = (
        Conversation.query
        .filter_by(document_id=doc_id, user_id=current_user.id)
        .order_by(Conversation.date.asc()).all()
    )
    resumes = Resume.query.filter_by(document_id=doc_id).order_by(Resume.id.desc()).all()
    quizzes = Quiz.query.filter_by(document_id=doc_id).order_by(Quiz.date_generation.desc()).all()

    return render_template(
        'user/document_view.html',
        document=document,
        historique=historique,
        resumes=resumes,
        quizzes=quizzes
    )


@main_bp.route('/document/<int:doc_id>/delete', methods=['POST'])
@login_required
def delete_document(doc_id):
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()
    titre    = document.titre

    try:
        file_path = document.blob_url or document.chemin_fichier
        if file_path:
            StorageService.delete_file(file_path, current_app.config)
        db.session.delete(document)
        db.session.commit()
        flash(f"Le document '{titre}' a été définitivement supprimé.", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {str(e)}", "danger")

    return redirect(url_for('main.documents'))
