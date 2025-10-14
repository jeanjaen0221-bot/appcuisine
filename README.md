# Fiche Cuisine Web

Application FastAPI pour générer des fiches cuisine à partir de texte brut (réservations / mails / Zenchef). Génération PDF incluse (A4, marges, Helvetica/Arial 12, titres en gras).

## Stack
- Python 3.11
- FastAPI
- Jinja2 (templates)
- fpdf2 (PDF)
- TailwindCSS (CDN)

## Lancer en local
1. Créez un environnement virtuel (recommandé)
   
   ```bash
   python -m venv .venv
   .venv/Scripts/activate  # Windows
   # source .venv/bin/activate  # macOS/Linux
   ```
2. Installez les dépendances
   
   ```bash
   pip install -r requirements.txt
   ```
3. Lancez l'app
   
   ```bash
   uvicorn main:app --reload
   ```
4. Ouvrez http://127.0.0.1:8000/ dans votre navigateur.

## Utilisation
- Collez le texte brut de plusieurs réservations dans la zone de texte.
- Cliquez sur "Générer la fiche" pour obtenir un aperçu texte.
- Cliquez sur "Télécharger le PDF" pour obtenir le PDF prêt à imprimer.

Les blocs de réservations sont détectés s'ils sont séparés par des lignes vides ou par une ligne `---`.

## Déploiement sur Railway
1. Créez un nouveau projet Railway et connectez votre repo.
2. Assurez-vous que les fichiers `requirements.txt` et `Procfile` sont à la racine du projet (ils le sont dans ce dossier).
3. Railway détectera `Procfile` et créera un service `web` avec la commande :
   
   ```
   web: uvicorn main:app --host 0.0.0.0 --port $PORT
   ```
4. Aucune variable d'environnement obligatoire pour cette version. (Optionnel: vous pouvez définir `PYTHONUNBUFFERED=1`).
5. Déployez. L'URL publique servira l'interface FastAPI/Jinja2.

## Format exact de la fiche
Le rendu texte et PDF suit la structure demandée, avec une table de suivi en bas. Les plats non précisés affichent "Menu non précisé". Si "Apportent leurs sandwiches" est présent, aucun plat n'est listé et une mention est ajoutée.

## Notes techniques
- Les PDF utilisent la police de base Helvetica (équivalent Arial) en 12pt, titres en gras. Le symbole de multiplication `x` est utilisé pour garantir la compatibilité avec les polices de base PDF.
- Le téléchargement PDF est géré via un cache mémoire temporaire identifié par un `token`.

## Améliorations possibles
- Persistance des PDF (Railway Volume ou S3).
- Historique des fiches et partage de liens.
- Tests unitaires du parser.
