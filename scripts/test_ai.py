import sys
sys.path.insert(0, '.')
from app import create_app
from app.models import Document
from app.services import AIService

app = create_app()
with app.app_context():
    # Lister tous les docs
    docs = Document.query.all()
    print('Documents disponibles:')
    for d in docs:
        t = d.texte_nettoye or d.texte_extrait or ''
        print(f'  #{d.id} [{d.titre}] - {len(t)} chars')

    # Tester sur le doc avec "virtualisation"
    doc = None
    for d in docs:
        t = d.texte_nettoye or d.texte_extrait or ''
        if 'virtualisation' in t.lower() or 'hyperviseur' in t.lower():
            doc = d
            break

    if not doc:
        doc = docs[-1] if docs else None

    if not doc:
        print('Pas de document')
        sys.exit()

    print(f'\nTest sur : {doc.titre}')
    texte = doc.texte_nettoye or doc.texte_extrait

    clean = AIService._clean_text_for_ai(texte)
    print(f'Original: {len(texte)} chars -> Nettoye: {len(clean)} chars')

    print('\n--- RESUME ---')
    resume = AIService.generate_summary(texte, num_sentences=5)
    print(resume[:800])

    print('\n--- CHAT: hyperviseur ---')
    rep = AIService.chat_with_document(texte, "qu'est-ce qu'un hyperviseur")
    print(rep[:600])

    print('\n--- CHAT: anneaux de protection ---')
    rep2 = AIService.chat_with_document(texte, "c'est quoi les anneaux de protection")
    print(rep2[:600])
