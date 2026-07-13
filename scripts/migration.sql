-- ============================================================
-- Script de migration : ajout des tables manquantes
-- Base de données : ai_study_assistant (XAMPP / MariaDB)
-- À exécuter dans phpMyAdmin ou le terminal MySQL
-- ============================================================

-- S'assurer qu'on utilise la bonne base
USE `ai_study_assistant`;

-- Supprimer les __pycache__ / anciens verrous si nécessaire
SET foreign_key_checks = 0;

-- ─── TABLE : resume ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS `resume` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `document_id` int(11) NOT NULL,
  `contenu` text NOT NULL,
  `date_generation` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_resume_document`
    FOREIGN KEY (`document_id`) REFERENCES `document` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ─── TABLE : quiz ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS `quiz` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `document_id` int(11) NOT NULL,
  `titre` varchar(255) NOT NULL,
  `score` int(11) DEFAULT NULL,
  `pourcentage` float DEFAULT NULL,
  `date_generation` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_quiz_document`
    FOREIGN KEY (`document_id`) REFERENCES `document` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ─── TABLE : quiz_question ───────────────────────────────────
CREATE TABLE IF NOT EXISTS `quiz_question` (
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ─── COLONNE texte_nettoye dans document (si absente) ────────
-- Cette colonne stocke le texte nettoyé extrait par PyMuPDF.
-- Elle s'ajoute à la colonne existante texte_extrait.
ALTER TABLE `document`
  ADD COLUMN IF NOT EXISTS `texte_nettoye` text DEFAULT NULL AFTER `texte_extrait`;

SET foreign_key_checks = 1;

-- ─── CRÉATION D'UN COMPTE ADMIN PAR DÉFAUT ───────────────────
-- Mot de passe hashé pour : Admin1234!
-- Généré avec werkzeug.security.generate_password_hash('Admin1234!')
-- Décommentez et adaptez si vous n'avez pas de compte admin existant :
-- INSERT IGNORE INTO `utilisateur`
--   (`nom`, `prenom`, `email`, `mot_de_passe`, `role`, `statut`, `date_inscription`)
-- VALUES
--   ('Admin', 'Super', 'admin@aistudy.fr',
--    'pbkdf2:sha256:600000$...', 'ADMIN', 'ACTIVE', NOW());

SELECT 'Migration terminée avec succès !' AS status;
