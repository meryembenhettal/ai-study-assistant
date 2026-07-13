import sys
sys.path.insert(0, '.')
from app import create_app
from app.models import Document
from app.services import AIService

app = create_app()
with app.app_context():
    doc = Document.query.filter_by(user_id=2).first()
    if not doc:
        print('Aucun document trouve pour user_id=2')
        # Essayer n'importe quel doc
        doc = Document.query.first()
    
    if not doc:
        print('Aucun document en base')
        sys.exit()

    print(f'Document : {doc.titre}')
    texte = doc.texte_nettoye or doc.texte_extrait or ''
    print(f'Texte : {len(texte)} caracteres')

    phrases = AIService._extract_content_sentences(texte)
    print(f'\nPhrases de contenu extraites : {len(phrases)}')
    for i, p in enumerate(phrases[:5]):
        print(f'  [{i+1}] {p[:110]}')

    print()
    questions = AIService.generate_quiz(texte, num_questions=10)
    print(f'Questions generees : {len(questions)}')
    print('=' * 60)
    for i, q in enumerate(questions):
        qtype = q['question_type']
        qtext = q['question_text'][:120]
        opts  = q.get('options', [])
        rep   = q['correct_answer'][:60]
        print(f'Q{i+1} [{qtype}] {qtext}')
        if opts:
            print(f'   Options: {opts}')
        print(f'   Reponse correcte: {rep}')
        print()
