from app import create_app

# Création de l'instance d'application
app = create_app()

if __name__ == '__main__':
    # Lancement du serveur de développement local sur le port 5000
    app.run(debug=True, port=5000)
