import os
import re
import fitz  # PyMuPDF
import json
import math
import random
from collections import Counter
from app.extensions import db
from app.models import Document, Resume, Quiz, QuizQuestion, Conversation


class PDFExtractorService:
    @staticmethod
    def extract_and_clean_text(file_path):
        """Extrait le texte d'un PDF et le nettoie."""
        doc = fitz.open(file_path)
        raw_pages = [page.get_text("blocks") for page in doc]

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

        raw_text = "\n".join(" ".join(b[4] for b in pb if b[6] == 0) for pb in raw_pages)
        cleaned_text = "\n\n".join(cleaned_paragraphs)
        return raw_text, cleaned_text


class AIService:
    FRENCH_STOPWORDS = {
        'le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', "d'", "l'", 'et', 'en', 'au', 'aux',
        'pour', 'dans', 'sur', 'ce', 'ces', 'cette', 'mon', 'son', 'ses', 'ton', 'tes', 'nos', 'vos', 'leurs',
        'qui', 'que', 'quoi', 'dont', 'où', 'comment', 'pourquoi', 'avec', 'par', 'sans', 'sous',
        'mais', 'ou', 'donc', 'or', 'ni', 'car', 'se', 'sa', 'est', 'sont', 'ont', 'a', 'avez',
        'suis', 'es', 'sommes', 'etes', 'ils', 'elles', 'nous', 'vous', 'je', 'tu', 'il', 'elle',
        'on', 'ne', 'pas', 'plus', 'leur', 'aussi', 'alors', 'comme', 'tout', 'tous', 'toute',
        'toutes', 'même', 'entre', 'après', 'avant', 'lors', 'très', 'bien', 'fait', 'être', 'avoir'
    }

    @classmethod
    def _clean_text_for_ai(cls, text):
        """
        Nettoyage profond du texte pour l'IA.
        Supprime les en-têtes intégrés, numéros de page/slide, dates, symboles spéciaux.
        """
        # ── Étape 1 : Nettoyage inline (dans chaque ligne) ────────────────
        # Supprimer les patterns "Titre du cours DD/MM/YYYY numéro"
        # ex : "Java Enterprise Edition 18/04/2026 7"
        text = re.sub(
            r'[A-ZÀ-Ÿa-zà-ÿ][A-ZÀ-Ÿa-zà-ÿ\s]{3,40}\d{2}/\d{2}/\d{4}\s*\d*\s*',
            ' ', text
        )
        # Supprimer les dates isolées DD/MM/YYYY ou YYYY-MM-DD
        text = re.sub(r'\b\d{2}/\d{2}/\d{4}\b', '', text)
        text = re.sub(r'\b\d{4}[–\-]\d{4}\b', '', text)
        # Supprimer les numéros de slide seuls précédés d'un espace (ex : " 14 ")
        text = re.sub(r'(?<!\d)\b(\d{1,3})\b(?!\d)', lambda m: '' if int(m.group()) < 200 and len(m.group()) <= 3 and not m.group().isalnum() else m.group(), text)
        # Supprimer les symboles spéciaux de liste
        text = re.sub(r'[❖▪•►→✓✗◆◇▸▹➢➤⚡★☆©®™]+', '', text)
        # Normaliser les espaces multiples
        text = re.sub(r'[ \t]{2,}', ' ', text)

        # ── Étape 2 : Traitement ligne par ligne ──────────────────────────
        lines = text.split('\n')
        clean_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            # Supprimer les tirets/puces en début de ligne
            line = re.sub(r'^[\-\*\–\—]+\s*', '', line).strip()
            if not line:
                continue
            # Ignorer les numéros de page seuls
            if re.match(r'^\d+\s*$', line):
                continue
            # Ignorer les en-têtes d'institution / chapitre
            if re.search(
                r'\b(Chapitre\s*\d|FPN|Sdsi|S[12]\s*[–\-]|Université|'
                r'Faculté|Pluridisciplinaire|Professeur|Enseignant|Module\s*:)\b',
                line, re.IGNORECASE
            ):
                continue
            # Ignorer les blocs de code (JSP, HTML, Java, Python, etc.)
            if re.search(
                r'(<[%/]|%>|<body|<form|<html|<input|<div|<head|<script|'
                r'out\.print|request\.get|response\.add|pageContext\.|'
                r'String\s+\w+=|int\s+\w+=|void\s+\w+|public\s+class|'
                r'@Override|import\s+java|package\s+\w+|\{\s*$|^\s*\}|'
                r'getParameter|setAttribute|getAttribute|sendRedirect)',
                line, re.IGNORECASE
            ):
                continue
            # Ignorer les lignes Weka / sklearn / pandas / outils IA
            if re.search(
                r'(Filtres?\s+Weka\s*:|Fonctions?\s+Python\s*:|'
                r'Filters?/(Un)?[Ss]upervised|'
                r'sklearn\.|pandas\.|numpy\.|scipy\.|'
                r'df\.drop|df\.fillna|df\.dropna|df\[|'
                r'MinMaxScaler|StandardScaler|SelectKBest|'
                r'PrincipalComponents|RandomProjection|'
                r'RemoveDuplicates|RemoveWithValues|ReplaceMissingValues|'
                r'AttributeSelection|PCA\(\))',
                line, re.IGNORECASE
            ):
                continue
            # Ignorer les lignes avec beaucoup de fonctions Python (liste de fonctions)
            func_count = len(re.findall(r'\w+\(\)', line))
            if func_count >= 2:
                continue
            # Ignorer les lignes qui ressemblent à du code (trop de caractères spéciaux)
            special_ratio = len(re.findall(r'[<>=%{}();@]', line)) / max(len(line), 1)
            if special_ratio > 0.06:
                continue
            # Ignorer les lignes trop courtes après nettoyage
            if len(line) < 30:
                continue
            # Ignorer les lignes qui ne sont que majuscules (titre)
            mots = line.split()
            if len(mots) <= 5 and all(m[0].isupper() for m in mots if m):
                continue
            # Nettoyer les espaces résiduels dans la ligne
            line = re.sub(r'\s+', ' ', line).strip()
            if len(line) >= 30:
                clean_lines.append(line)

        # ── Étape 3 : Regrouper en paragraphes cohérents ─────────────────
        paragraphs = []
        current = []
        for line in clean_lines:
            current.append(line)
            if line.endswith('.') or line.endswith('?') or line.endswith('!') or line.endswith(';'):
                p = ' '.join(current).strip()
                if len(p) > 40:
                    paragraphs.append(p)
                current = []
        if current:
            p = ' '.join(current).strip()
            if len(p) > 40:
                paragraphs.append(p)

        return '\n\n'.join(paragraphs)

    @staticmethod
    def _tokenize_sentences(text):
        sentences = re.split(r'(?<=[.!?;])\s+', text)
        return [s.strip() for s in sentences if len(s.strip()) > 20]

    @staticmethod
    def _tokenize_words(text):
        words = re.findall(r'\b[a-zA-ZÀ-ÿ\-]+\b', text.lower())
        return [w for w in words if w not in AIService.FRENCH_STOPWORDS and len(w) > 2]

    @classmethod
    def _is_title_or_garbage(cls, sentence):
        """Détecte les titres, en-têtes, noms d'auteurs, numéros de page."""
        s = sentence.strip()
        if len(s) < 45:
            return True
        # Puce ou liste
        if re.match(r'^[\•\-\*\–\►\→\✓]\s', s):
            return True
        # Année scolaire
        if re.search(r'\d{4}\s*[–\-]\s*\d{4}', s):
            return True
        # Numéro de chapitre
        if re.match(r'^(chapitre|partie|section|page|ch\.?)\s*\d', s, re.IGNORECASE):
            return True
        # Trop peu de mots longs (titre court)
        mots = [m for m in s.split() if len(m) > 3]
        if len(mots) < 5:
            return True
        # Tous les mots commencent par une majuscule → titre
        words = s.split()
        if len(words) <= 8 and sum(1 for w in words if w[0].isupper()) >= len(words) - 1:
            return True
        return False

    @classmethod
    def _extract_content_sentences(cls, text, min_len=55, max_len=320):
        """Extrait uniquement les phrases de contenu pédagogique réel, sans code."""
        raw = re.split(r'(?<=[.!?])\s+|\n{2,}', text)
        good = []
        seen = set()
        VERBS = re.compile(
            r'\b(est|sont|peut|permet|utilisé|utilise|définit|définissent|'
            r'représente|contient|inclut|effectue|exécute|fournit|assure|garantit|'
            r'crée|créé|gère|gèrent|permettent|consiste|désigne|appelle|appelé|'
            r'stocke|stocké|traite|traité|configure|configuré|offre|dispose|'
            r'nécessite|requiert|implique|compose|constitue|comprend|comprennent)\b',
            re.IGNORECASE
        )
        CODE_PATTERN = re.compile(
            r'(<[%/]|%>|<body|<form|<html|<input|<div|<head|<script|'
            r'out\.print|request\.get|response\.add|pageContext\.|'
            r'String\s+\w+=|int\s+\w+=|void\s+\w+|public\s+class|'
            r'@Override|import\s+java|package\s+\w+|\{\s*$|^\s*\}|'
            r'getParameter|setAttribute|getAttribute|sendRedirect|'
            r'Cookie\s+\w+|\.addCookie|\.setMaxAge|'
            r'Filtres?\s+Weka\s*:|Fonctions?\s+Python\s*:|'
            r'Filters?/(Un)?[Ss]upervised|'
            r'sklearn\.|pandas\.|numpy\.|scipy\.|'
            r'df\.drop|df\.fillna|df\.dropna|df\[|'
            r'MinMaxScaler|StandardScaler|SelectKBest|'
            r'PrincipalComponents|RandomProjection|'
            r'RemoveDuplicates|RemoveWithValues|ReplaceMissingValues|'
            r'AttributeSelection)',
            re.IGNORECASE
        )
        for s in raw:
            s = s.strip()
            s = re.sub(r'^[\•\-\*\–\►\→\✓]\s+', '', s)
            s = re.sub(r'\s+', ' ', s)
            if len(s) < min_len or len(s) > max_len:
                continue
            if cls._is_title_or_garbage(s):
                continue
            # Filtrer le code
            if CODE_PATTERN.search(s):
                continue
            special_ratio = len(re.findall(r'[<>=%{}();@]', s)) / max(len(s), 1)
            if special_ratio > 0.06:
                continue
            if not VERBS.search(s):
                continue
            key = s[:65].lower()
            if key in seen:
                continue
            seen.add(key)
            good.append(s)
        return good

    @classmethod
    def generate_summary(cls, text, num_sentences=8):
        """
        Génère un résumé extractif propre basé sur TF-IDF.
        Double nettoyage : _clean_text_for_ai + _extract_content_sentences.
        """
        if not text or len(text.strip()) < 50:
            return "Texte insuffisant pour générer un résumé."

        # ── 1. Nettoyage profond (supprime dates, numéros, symboles) ─────
        clean = cls._clean_text_for_ai(text)
        if len(clean.strip()) < 50:
            clean = text  # Fallback

        # ── 2. Extraire uniquement les phrases de contenu pédagogique ────
        content_sentences = cls._extract_content_sentences(clean, min_len=50, max_len=500)

        if not content_sentences:
            # Fallback : tokenisation simple sur le texte nettoyé
            content_sentences = [
                s.strip() for s in re.split(r'(?<=[.!?;])\s+', clean)
                if len(s.strip()) >= 50
            ]

        if len(content_sentences) <= num_sentences:
            return '\n\n'.join(content_sentences[:num_sentences])

        # ── 3. Scoring TF-IDF ────────────────────────────────────────────
        words = cls._tokenize_words(clean)
        word_frequencies = Counter(words)
        if not word_frequencies:
            return '\n\n'.join(content_sentences[:num_sentences])

        max_freq = max(word_frequencies.values())
        word_scores = {w: f / max_freq for w, f in word_frequencies.items()}

        sentence_scores = {}
        for idx, sentence in enumerate(content_sentences):
            sw = cls._tokenize_words(sentence)
            if not sw:
                sentence_scores[idx] = 0
                continue
            score = sum(word_scores.get(w, 0) for w in sw)
            sentence_scores[idx] = score / (math.log(len(sw) + 1) + 1)

        # ── 4. Sélectionner les meilleures phrases en ordre d'apparition ─
        top_indices = sorted(sentence_scores, key=sentence_scores.get, reverse=True)[:num_sentences]
        top_indices.sort()
        return '\n\n'.join(content_sentences[idx] for idx in top_indices)

    @classmethod
    def generate_quiz(cls, text, num_questions=10):
        """
        Génère un QCM intelligent basé sur le contenu réel du document.
        Filtre les titres/en-têtes. Types : MCQ, Vrai/Faux, Compléter.
        """
        questions = []
        content_sentences = cls._extract_content_sentences(text)
        words_all = cls._tokenize_words(text)
        word_freq = Counter(words_all)

        # Concepts clés : mots techniques fréquents > 4 lettres
        key_concepts = [
            w for w, f in word_freq.most_common(50)
            if len(w) > 4 and w.isalpha() and f >= 2
            and w not in cls.FRENCH_STOPWORDS
        ]

        # Fallback si peu de phrases de contenu
        if len(content_sentences) < 3:
            content_sentences = [
                re.sub(r'^[\•\-\*\–\►\→\✓]\s+', '', s.strip())
                for s in re.split(r'(?<=[.!?])\s+|\n', text)
                if 45 < len(s.strip()) < 350
                and not cls._is_title_or_garbage(s.strip())
            ]

        random.shuffle(content_sentences)
        used_sentences = set()

        # ── TYPE 1 : QCM à 4 choix ──────────────────────────────────────
        # Prend une phrase de contenu, remplace un concept clé par un blanc
        mcq_target = max(4, num_questions // 2)
        mcq_added = 0

        for sentence in content_sentences:
            if mcq_added >= mcq_target:
                break
            found_concept = None
            for c in key_concepts:
                if re.search(rf'\b{re.escape(c)}\b', sentence, re.IGNORECASE):
                    found_concept = c
                    break
            if not found_concept:
                continue
            key = sentence[:55]
            if key in used_sentences:
                continue
            used_sentences.add(key)

            blanked = re.sub(
                rf'\b{re.escape(found_concept)}\b', '___________',
                sentence, count=1, flags=re.IGNORECASE
            )
            distractors = [c for c in key_concepts if c.lower() != found_concept.lower()]
            random.shuffle(distractors)
            options = [found_concept.capitalize()] + [d.capitalize() for d in distractors[:3]]
            if len(options) < 4:
                options += ["Système", "Processus", "Ressource"][:4 - len(options)]
            random.shuffle(options)

            questions.append({
                "question_text": f"Quel est le terme manquant dans cette phrase du cours ?\n\n« {blanked} »",
                "question_type": "MCQ",
                "options": options[:4],
                "correct_answer": found_concept.capitalize(),
                "explanation": f"La phrase complète est : « {sentence} »"
            })
            mcq_added += 1

        # ── TYPE 2 : Vrai ou Faux ─────────────────────────────────────────
        # Phrase réelle (Vrai) ou phrase altérée avec un mauvais terme (Faux)
        tf_target = max(3, num_questions // 4)
        tf_added = 0
        tf_pool = [s for s in content_sentences if s[:55] not in used_sentences]
        random.shuffle(tf_pool)

        for sentence in tf_pool:
            if tf_added >= tf_target:
                break
            key = sentence[:55]
            if key in used_sentences:
                continue
            used_sentences.add(key)

            make_false = random.choice([True, False])
            display = sentence
            if make_false:
                altered = sentence
                for c in key_concepts:
                    if re.search(rf'\b{re.escape(c)}\b', sentence, re.IGNORECASE):
                        alts = [x for x in key_concepts if x.lower() != c.lower()]
                        if alts:
                            rep = random.choice(alts)
                            altered = re.sub(
                                rf'\b{re.escape(c)}\b', rep,
                                sentence, count=1, flags=re.IGNORECASE
                            )
                            break
                if altered == sentence:
                    make_false = False
                else:
                    display = altered

            correct = "Faux" if make_false else "Vrai"
            expl = (
                f"Faux. La formulation correcte dans le cours est : « {sentence} »"
                if make_false
                else "Vrai. Cette affirmation est extraite directement du document."
            )

            questions.append({
                "question_text": f"Vrai ou Faux ?\n\n« {display} »",
                "question_type": "TF",
                "options": ["Vrai", "Faux"],
                "correct_answer": correct,
                "explanation": expl
            })
            tf_added += 1

        # ── TYPE 3 : Compléter la phrase ─────────────────────────────────
        fill_target = max(3, num_questions // 4)
        fill_added = 0
        fill_pool = [s for s in content_sentences if s[:55] not in used_sentences]
        random.shuffle(fill_pool)

        for sentence in fill_pool:
            if fill_added >= fill_target:
                break
            # Mot technique : > 5 lettres, fréquent dans le doc
            mots_tech = [
                m for m in re.findall(r'\b[a-zA-ZÀ-ÿ\-]{6,}\b', sentence)
                if m.lower() in word_freq
                and word_freq[m.lower()] >= 2
                and m.lower() not in cls.FRENCH_STOPWORDS
            ]
            if not mots_tech:
                continue
            mot = mots_tech[0]
            key = sentence[:55]
            if key in used_sentences:
                continue
            used_sentences.add(key)

            blanked = re.sub(rf'\b{re.escape(mot)}\b', '___________', sentence, count=1)
            questions.append({
                "question_text": f"Complétez la phrase du cours avec le terme exact :\n\n« {blanked} »",
                "question_type": "FILL",
                "options": [],
                "correct_answer": mot.lower(),
                "explanation": f"Le terme manquant est « {mot} ». Phrase complète : « {sentence} »"
            })
            fill_added += 1

        # Mélanger l'ordre final
        random.shuffle(questions)
        return questions[:num_questions]

    @classmethod
    def chat_with_document(cls, text, query):
        """Recherche sémantique locale TF-IDF pour répondre aux questions."""
        if not text or not query:
            return "Aucune information disponible pour répondre."

        # ── 1. Nettoyage profond du texte avant recherche ──────────────────
        clean_text = cls._clean_text_for_ai(text)
        if len(clean_text.strip()) < 100:
            clean_text = text  # Fallback

        # ── 2. Découper en paragraphes utiles ──────────────────────────────
        paragraphs = [p.strip() for p in clean_text.split('\n\n') if len(p.strip()) > 40]
        if not paragraphs:
            paragraphs = [p.strip() for p in clean_text.split('\n') if len(p.strip()) > 40]
        if not paragraphs:
            return "Le document ne contient pas assez de texte pour répondre à cette question."

        # ── 3. Tokeniser la question ───────────────────────────────────────
        query_words = cls._tokenize_words(query)
        # Ajouter aussi les mots bruts sans stop-words pour améliorer le recall
        query_raw = [w.lower() for w in re.findall(r'\b[a-zA-ZÀ-ÿ]{3,}\b', query)
                     if w.lower() not in cls.FRENCH_STOPWORDS]
        all_query_words = list(set(query_words + query_raw))

        if not all_query_words:
            return "Je n'ai pas compris votre question. Pouvez-vous la reformuler avec des mots-clés du cours ?"

        # ── 4. TF-IDF sur les paragraphes ─────────────────────────────────
        num_docs = len(paragraphs)
        idf = {}
        for word in all_query_words:
            docs_with_word = sum(1 for p in paragraphs if word in p.lower())
            idf[word] = math.log((num_docs + 1) / (docs_with_word + 1)) + 1

        scored = []
        for p in paragraphs:
            p_words = cls._tokenize_words(p)
            p_freq = Counter(p_words)
            score = sum(p_freq.get(w, 0) * idf.get(w, 1) for w in all_query_words)
            len_p = math.sqrt(sum(f ** 2 for f in p_freq.values())) if p_freq else 1
            score = score / len_p if len_p > 0 else 0
            scored.append((score, p))

        scored.sort(key=lambda x: x[0], reverse=True)
        best_score, best_paragraph = scored[0]

        # ── 5. Construire une réponse formatée ─────────────────────────────
        if best_score <= 0.02:
            # Pas de résultat pertinent — donner quand même les 2 meilleurs passages
            top2 = [p for _, p in scored[:2] if _]
            intro = "Je n'ai pas trouvé de définition précise dans le document, mais voici les passages les plus proches :\n\n"
            return intro + "\n\n---\n\n".join(top2)

        # Récupérer les 2-3 meilleurs passages pour une réponse riche
        top_passages = [p for score, p in scored[:3] if score > 0.01]

        # Formatage de la réponse
        if len(top_passages) == 1:
            return top_passages[0]
        else:
            return "\n\n".join(top_passages)


class StorageService:
    @staticmethod
    def save_file(file, filename, config):
        """Sauvegarde un fichier (Azure Blob ou local)."""
        connection_string = config.get('AZURE_STORAGE_CONNECTION_STRING')
        container_name = config.get('AZURE_STORAGE_CONTAINER_NAME')

        if connection_string:
            try:
                from azure.storage.blob import BlobServiceClient
                blob_service_client = BlobServiceClient.from_connection_string(connection_string)
                blob_client = blob_service_client.get_blob_client(container=container_name, blob=filename)
                file.seek(0)
                blob_client.upload_blob(file, overwrite=True)
                return blob_client.url
            except Exception as e:
                print(f"Erreur Azure Blob (fallback local) : {e}")

        upload_folder = config.get('UPLOAD_FOLDER')
        if not os.path.exists(upload_folder):
            os.makedirs(upload_folder)
        file_path = os.path.join(upload_folder, filename)
        file.seek(0)
        file.save(file_path)
        return file_path

    @staticmethod
    def delete_file(file_path, config):
        """Supprime un fichier local ou Azure Blob."""
        if file_path.startswith("http"):
            connection_string = config.get('AZURE_STORAGE_CONNECTION_STRING')
            container_name = config.get('AZURE_STORAGE_CONTAINER_NAME')
            if connection_string:
                try:
                    from azure.storage.blob import BlobServiceClient
                    filename = file_path.split('/')[-1]
                    client = BlobServiceClient.from_connection_string(connection_string)
                    client.get_blob_client(container=container_name, blob=filename).delete_blob()
                    return True
                except Exception as e:
                    print(f"Erreur suppression Azure : {e}")
                    return False
        else:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
        return False
