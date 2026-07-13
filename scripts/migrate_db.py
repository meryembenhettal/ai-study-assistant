"""
Script de migration : ajoute les colonnes et tables manquantes dans MariaDB XAMPP.
Usage : python scripts/migrate_db.py
"""
import pymysql

# Connexion à MariaDB (XAMPP - pas de mot de passe)
conn = pymysql.connect(
    host='localhost',
    user='root',
    password='',
    database='ai_study_assistant',
    charset='utf8mb4'
)
cur = conn.cursor()

print("=== Migration de la base ai_study_assistant ===\n")

# 1. Ajouter la colonne texte_nettoye dans document si absente
cur.execute("SHOW COLUMNS FROM `document` LIKE 'texte_nettoye'")
if cur.fetchone():
    print("[OK] Colonne 'texte_nettoye' existe deja dans 'document'.")
else:
    cur.execute(
        "ALTER TABLE `document` ADD COLUMN `texte_nettoye` TEXT DEFAULT NULL AFTER `texte_extrait`"
    )
    conn.commit()
    print("[+] Colonne 'texte_nettoye' ajoutee dans 'document'.")

# 2. Table resume
cur.execute("SHOW TABLES LIKE 'resume'")
if cur.fetchone():
    print("[OK] Table 'resume' existe deja.")
else:
    cur.execute("""
        CREATE TABLE `resume` (
          `id` int(11) NOT NULL AUTO_INCREMENT,
          `document_id` int(11) NOT NULL,
          `contenu` text NOT NULL,
          `date_generation` datetime DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (`id`),
          CONSTRAINT `fk_resume_doc`
            FOREIGN KEY (`document_id`) REFERENCES `document` (`id`) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    conn.commit()
    print("[+] Table 'resume' creee.")

# 3. Table quiz
cur.execute("SHOW TABLES LIKE 'quiz'")
if cur.fetchone():
    print("[OK] Table 'quiz' existe deja.")
else:
    cur.execute("""
        CREATE TABLE `quiz` (
          `id` int(11) NOT NULL AUTO_INCREMENT,
          `document_id` int(11) NOT NULL,
          `titre` varchar(255) NOT NULL,
          `score` int(11) DEFAULT NULL,
          `pourcentage` float DEFAULT NULL,
          `date_generation` datetime DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY (`id`),
          CONSTRAINT `fk_quiz_doc`
            FOREIGN KEY (`document_id`) REFERENCES `document` (`id`) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    conn.commit()
    print("[+] Table 'quiz' creee.")

# 4. Table quiz_question
cur.execute("SHOW TABLES LIKE 'quiz_question'")
if cur.fetchone():
    print("[OK] Table 'quiz_question' existe deja.")
else:
    cur.execute("""
        CREATE TABLE `quiz_question` (
          `id` int(11) NOT NULL AUTO_INCREMENT,
          `quiz_id` int(11) NOT NULL,
          `question_texte` text NOT NULL,
          `type_question` varchar(50) NOT NULL,
          `options` text DEFAULT NULL,
          `bonne_reponse` text NOT NULL,
          `explication` text DEFAULT NULL,
          `reponse_utilisateur` text DEFAULT NULL,
          `est_correcte` tinyint(1) DEFAULT NULL,
          PRIMARY KEY (`id`),
          CONSTRAINT `fk_qq_quiz`
            FOREIGN KEY (`quiz_id`) REFERENCES `quiz` (`id`) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    conn.commit()
    print("[+] Table 'quiz_question' creee.")

cur.close()
conn.close()

print("\n=== Migration terminee avec succes ! ===")
print("Relancez le serveur Flask : py run.py")
