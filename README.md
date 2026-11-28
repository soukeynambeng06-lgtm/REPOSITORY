# MY DATA APP — Version française

Application Streamlit de collecte et d'analyse de données.

## Fonctionnalités
- Scraping des livres (Books to Scrape), voitures (Gaaraas) et motos (Dakar-Auto) avec **Selenium** et Chrome.
- Téléchargement des exports Excel/CSV bruts.
- Consultation des 11 bulletins climatologiques ANACIM en PDF.
- Tableau de bord des données nettoyées (SQLite/CSV).
- Formulaires d'évaluation KoboToolbox et Google Forms.

## Installation locale
```bash
python -m venv .venv
# Windows : .venv\Scripts\activate
# macOS/Linux : source .venv/bin/activate
pip install -r requirements.txt
streamlit run my_streamlit_app.py
```

Chrome ou Chromium doit être installé pour le scraping Selenium.

## Déploiement Streamlit Cloud
Le fichier `packages.txt` installe Chromium et son pilote. Déployer le dossier du projet contenant `my_streamlit_app.py`, `requirements.txt`, `packages.txt`, `.streamlit/` et `data/`.

## Données
Le dossier `data/` contient la base SQLite, les exports bruts, les CSV nettoyés et les bulletins ANACIM. Ne pas renommer les fichiers sources sans adapter les chemins dans le code.

## À savoir
Les bulletins ANACIM sont des documents PDF : leur consultation est intégrée à l'application et leur extraction tabulaire utilise pdfplumber. Selenium est utilisé pour les trois sites web.
