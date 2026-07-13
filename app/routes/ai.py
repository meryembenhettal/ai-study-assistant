from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Document, Resume, Quiz, QuizQuestion, Conversation
from app.services import AIService
import json

ai_bp = Blueprint('ai', __name__, url_prefix='/ai')


# ─── Résumé ───────────────────────────────────────────────────────────────────

@ai_bp.route('/summarize/<int:doc_id>', methods=['POST'])
@login_required
def summarize(doc_id):
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()

    if not document.texte_nettoye or len(document.texte_nettoye.strip()) < 50:
        # Essayer texte_extrait en fallback
        texte = document.texte_extrait or ''
        if len(texte.strip()) < 50:
            flash("Le document ne contient pas assez de texte pour être résumé.", "warning")
            return redirect(url_for('main.view_document', doc_id=doc_id))
    else:
        texte = document.texte_nettoye

    try:
        contenu_resume = AIService.generate_summary(texte, num_sentences=6)
        # Upsert : mettre à jour si déjà existant, sinon créer
        resume = Resume.query.filter_by(document_id=doc_id).first()
        if resume:
            resume.contenu = contenu_resume
        else:
            resume = Resume(document_id=doc_id, contenu=contenu_resume)
            db.session.add(resume)
        db.session.commit()
        flash("Résumé IA généré avec succès !", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la génération du résumé : {str(e)}", "danger")

    return redirect(url_for('main.view_document', doc_id=doc_id, tab='summary'))


# ─── QCM ──────────────────────────────────────────────────────────────────────

@ai_bp.route('/quiz/<int:doc_id>', methods=['POST'])
@login_required
def generate_quiz(doc_id):
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()

    texte = document.texte_nettoye or document.texte_extrait or ''
    if len(texte.strip()) < 100:
        flash("Le document est trop court pour générer un QCM.", "warning")
        return redirect(url_for('main.view_document', doc_id=doc_id))

    try:
        questions_data = AIService.generate_quiz(texte)

        if not questions_data:
            flash("Impossible d'extraire suffisamment de notions clés pour ce QCM.", "warning")
            return redirect(url_for('main.view_document', doc_id=doc_id))

        # Créer le Quiz (titre = champ du schéma MariaDB)
        quiz = Quiz(
            document_id=doc_id,
            titre=f"QCM d'auto-évaluation – {document.titre}"
        )
        db.session.add(quiz)
        db.session.flush()  # Obtenir l'ID

        for q in questions_data:
            question = QuizQuestion(
                quiz_id=quiz.id,
                question_texte=q["question_text"],
                type_question=q["question_type"],
                bonne_reponse=q["correct_answer"],
                explication=q.get("explanation", "")
            )
            question.options = q.get("options", [])
            db.session.add(question)

        db.session.commit()
        flash("QCM de révision généré avec succès ! Répondez aux questions ci-dessous.", "success")
        return redirect(url_for('ai.take_quiz', quiz_id=quiz.id))

    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la génération du QCM : {str(e)}", "danger")
        return redirect(url_for('main.view_document', doc_id=doc_id))


@ai_bp.route('/quiz/take/<int:quiz_id>', methods=['GET', 'POST'])
@login_required
def take_quiz(quiz_id):
    quiz = (
        Quiz.query
        .join(Document)
        .filter(Quiz.id == quiz_id, Document.user_id == current_user.id)
        .first_or_404()
    )
    questions = QuizQuestion.query.filter_by(quiz_id=quiz_id).all()

    if request.method == 'POST':
        correct_count = 0
        total_questions = len(questions)

        for q in questions:
            user_ans = request.form.get(f"question_{q.id}", "").strip()
            is_correct = False

            if q.type_question == 'MATCH':
                correct_pairs = json.loads(q.bonne_reponse)
                submitted_pairs = {}
                for term in correct_pairs.keys():
                    submitted_pairs[term] = request.form.get(f"match_{q.id}_{term}", "").strip()
                user_ans = json.dumps(submitted_pairs)
                is_correct = submitted_pairs == correct_pairs
            elif q.type_question in ['FILL', 'SHORT']:
                is_correct = user_ans.lower() == q.bonne_reponse.lower()
            else:
                is_correct = user_ans.lower() == q.bonne_reponse.lower()

            q.reponse_utilisateur = user_ans
            q.est_correcte = is_correct
            if is_correct:
                correct_count += 1

        quiz.score = correct_count
        quiz.pourcentage = (correct_count / total_questions * 100) if total_questions > 0 else 0
        db.session.commit()
        flash("QCM corrigé avec succès ! Consultez vos résultats.", "success")
        return redirect(url_for('ai.quiz_result', quiz_id=quiz.id))

    # Préparer les questions pour le template
    formatted_questions = [
        {
            "id": q.id,
            "text": q.question_texte,
            "type": q.type_question,
            "options": q.options
        }
        for q in questions
    ]

    return render_template('user/quiz.html', quiz=quiz, questions=formatted_questions)


@ai_bp.route('/quiz/result/<int:quiz_id>')
@login_required
def quiz_result(quiz_id):
    quiz = (
        Quiz.query
        .join(Document)
        .filter(Quiz.id == quiz_id, Document.user_id == current_user.id)
        .first_or_404()
    )
    questions = QuizQuestion.query.filter_by(quiz_id=quiz_id).all()

    processed_questions = []
    for q in questions:
        user_answer_display = q.reponse_utilisateur
        correct_answer_display = q.bonne_reponse

        if q.type_question == 'MATCH':
            try:
                user_answer_display = json.loads(q.reponse_utilisateur) if q.reponse_utilisateur else {}
                correct_answer_display = json.loads(q.bonne_reponse)
            except Exception:
                user_answer_display = {}
                correct_answer_display = {}

        processed_questions.append({
            "id": q.id,
            "text": q.question_texte,
            "type": q.type_question,
            "user_answer": user_answer_display,
            "correct_answer": correct_answer_display,
            "explanation": q.explication,
            "is_correct": q.est_correcte,
            "options": q.options
        })

    return render_template('user/quiz_result.html', quiz=quiz, questions=processed_questions)


# ─── Chat / Conversation ──────────────────────────────────────────────────────

@ai_bp.route('/chat/<int:doc_id>', methods=['POST'])
@login_required
def chat(doc_id):
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()
    query_msg = request.form.get('message', '').strip()

    if not query_msg:
        flash("La question ne peut pas être vide.", "warning")
        return redirect(url_for('main.view_document', doc_id=doc_id))

    texte = document.texte_nettoye or document.texte_extrait or ''

    try:
        reponse = AIService.chat_with_document(texte, query_msg)
        entree = Conversation(
            document_id=doc_id,
            user_id=current_user.id,
            question=query_msg,
            reponse=reponse
        )
        db.session.add(entree)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur de l'assistant : {str(e)}", "danger")

    return redirect(url_for('main.view_document', doc_id=doc_id))

