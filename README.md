# AI Study Assistant

**AI Study Assistant** est une plateforme web complète et intelligente conçue pour aider les étudiants à organiser leurs cours au format PDF et à optimiser leurs révisions. Grâce à un moteur d'intelligence artificielle locale (sans API tierce payante ni dépendance réseau obligatoire), la plateforme permet d'extraire le texte des cours, d'en générer des résumés concis, de créer des QCM d'auto-évaluation interactifs et de dialoguer directement avec le document.

---

## 🚀 Technologies Utilisées

*   **Backend** : Python 3.12, Flask, Flask-SQLAlchemy (ORM), Flask-Login (Sessions), Flask-WTF (Formulaires & CSRF).
*   **Traitement de texte & IA Locale** : PyMuPDF (Extraction de texte PDF), Algorithmes locaux de fréquence de mots TF-IDF (pour le résumé et la recherche sémantique du chat).
*   **Base de données** : MySQL / MariaDB (en production) & SQLite (en développement local out-of-the-box).
*   **Frontend** : HTML5, CSS3 (Design personnalisé sombre premium, animations), Bootstrap 5, Bootstrap Icons.
*   **Déploiement Cloud** : Microsoft Azure App Service, Azure Database for MySQL, Azure Blob Storage (stockage cloud hybride).

---

## 📁 Structure du Projet

```
ai_study_assistant/
├── app/
│   ├── routes/
│   │   ├── __init__.py      # Package des blueprints de routage
│   │   ├── admin.py         # Routes administrateur (gestion utilisateurs, matières)
│   │   ├── ai.py            # Routes IA (résumés, QCM, Chat)
│   │   ├── auth.py          # Routes d'authentification (login, register, logout)
│   │   ├── forms.py         # Formulaires Flask-WTF (sécurité, validation)
│   │   └── main.py          # Routes principales étudiant (dashboard, upload, documents)
│   ├── static/
│   │   └── css/
│   │       └── style.css    # Thème sombre premium personnalisé et animations
│   ├── templates/
│   │   ├── base.html        # Gabarit de base de l'application
│   │   ├── index.html       # Page d'accueil publique (Landing page)
│   │   ├── admin/
│   │   │   └── dashboard.html# Tableau de bord d'administration
│   │   ├── auth/
│   │   │   ├── login.html   # Page de connexion
│   │   │   └── register.html# Page d'inscription
│   │   └── user/
│   │       ├── dashboard.html# Tableau de bord étudiant (statistiques, actions)
│   │       ├── document_view.html# Espace d'étude (texte, résumés, QCM, Chat)
│   │       ├── documents.html# Liste globale des documents de l'étudiant
│   │       ├── quiz.html    # Formulaire de QCM interactif (6 types de questions)
│   │       └── quiz_result.html# Correction détaillée et progression du QCM
│   ├── __init__.py          # Factory de l'application Flask
│   ├── config.py            # Configuration globale (Locale & Azure)
│   ├── extensions.py        # Centralisation des extensions (db, login_manager, csrf)
│   ├── models.py            # Modèles de données SQLAlchemy ORM
│   └── services.py          # Moteurs IA, extracteur PDF et stockage hybride
│
├── instance/                # Base SQLite locale créée automatiquement au démarrage
├── scripts/
│   └── create_admin.py      # Script CLI pour créer un compte admin
├── uploads/                 # Stockage local de secours pour les PDF
├── requirements.txt         # Dépendances du projet
└── run.py                   # Point d'entrée de l'application
```

---

## 💻 Installation et Configuration en Local

### Étape 1 : Préparation de la base de données MySQL
Pour connecter l'application à votre serveur MySQL local via **MySQL Workbench** :
1.  Connectez-vous à votre instance locale de MySQL.
2.  Créez une nouvelle base de données en exécutant la requête suivante :
    ```sql
    CREATE DATABASE ai_study_assistant CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
    ```

### Étape 2 : Configuration des variables d'environnement
À la racine du projet (`ai_study_assistant/`), créez un fichier nommé `.env` et configurez vos accès MySQL :
```env
SECRET_KEY=votre_cle_secrete_arbitraire_de_session
AZURE_MYSQL_HOST=127.0.0.1
AZURE_MYSQL_USER=root
AZURE_MYSQL_PASSWORD=votre_mot_de_passe_mysql
AZURE_MYSQL_DB=ai_study_assistant
```
*Note : Si ces variables d'environnement ne sont pas définies, l'application utilisera automatiquement une base SQLite locale (`instance/ai_study_assistant.db`) pour que le projet fonctionne sans installation de serveur.*

### Étape 3 : Lancement de l'application
1.  Lancez le serveur de développement Flask :
    ```bash
    py run.py
    ```
    *(ou `python run.py` selon votre configuration)*.
2.  Ouvrez votre navigateur sur : [http://127.0.0.1:5000](http://127.0.0.1:5000).

### Étape 4 : Création d'un compte Administrateur
Vous pouvez créer un administrateur de deux façons :
*   **Par l'interface web** : Le premier compte créé lors de l'inscription via l'interface web reçoit automatiquement le rôle `ADMIN`. Les comptes suivants recevront le rôle `USER` (étudiant).
*   **Par script de ligne de commande (CLI)** :
    Lancez la commande suivante dans votre terminal et suivez les instructions :
    ```bash
    py scripts/create_admin.py
    ```

---

## ☁️ Déploiement sur Microsoft Azure

Cette application a été conçue pour être déployée facilement sur Microsoft Azure.

### 1. Azure App Service (Linux Web App)
Lors de la configuration de votre Web App sur Azure :
*   **Runtime** : Python 3.12.
*   **Commande de démarrage** (Startup Command) à spécifier dans la section Configuration de la console Azure :
    ```bash
    gunicorn --bind=0.0.0.0 --timeout 600 run:app
    ```

### 2. Azure Database for MySQL
Dans la configuration de votre App Service, ajoutez les variables d'environnement suivantes sous forme d'Application Settings pour connecter votre base de données cloud :
*   `AZURE_MYSQL_HOST` : Adresse du serveur Azure Database for MySQL.
*   `AZURE_MYSQL_USER` : Nom de l'utilisateur de la base de données.
*   `AZURE_MYSQL_PASSWORD` : Mot de passe de la base de données.
*   `AZURE_MYSQL_DB` : Nom de la base de données.

### 3. Azure Blob Storage (Stockage des PDF)
Pour éviter que les PDF téléchargés ne soient effacés lors des redémarrages de l'App Service Azure (le système de fichiers d'App Service étant éphémère), configurez Azure Blob Storage :
1.  Créez un compte de stockage Azure Storage et un conteneur nommé `study-documents`.
2.  Ajoutez l'Application Setting suivant dans votre App Service :
    *   `AZURE_STORAGE_CONNECTION_STRING` : La chaîne de connexion de votre compte de stockage Azure.
    *   `AZURE_STORAGE_CONTAINER_NAME` : `study-documents` (par défaut).
L'application basculera automatiquement son stockage sur Azure Blob Storage dès que cette variable d'environnement sera détectée.
