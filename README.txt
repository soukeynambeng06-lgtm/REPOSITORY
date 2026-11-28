MY DATA APP - VERSION AMELIOREE

1) Décompresser le dossier.
2) Ouvrir le dossier My_Streamlit_app dans VS Code.
3) Dans le terminal, créer/activer un environnement virtuel si souhaité.
4) Installer les dépendances :
   pip install -r requirements.txt
5) Lancer :
   streamlit run my_streamlit_app.py

DONNEES FOURNIES
- SQLite : data/Projet.db (tables Books_table, Gaaraas_table, Motos_table, Meteo_table)
- CSV nettoyés : data/*_nettoyees.csv
- Exports Web Scraper : fichiers Excel dans data/
- Bulletins ANACIM : data/bulletins_anacim/Bulletins_2020 et Bulletins_2021

IMPORTANT - FORMULAIRES
Les formulaires Kobo et Google sont des services externes. Le code Streamlit ne peut pas forcer leur page de confirmation à rediriger automatiquement. Pour un vrai retour après envoi, configure l'URL publique de l'application dans les paramètres de fin Kobo et ajoute cette URL au message de confirmation Google Forms. Renseigne aussi APP_URL en haut de my_streamlit_app.py.

SCRAPING
- Livres et Gaaraas : collecte Selenium en direct.
- Motos : chargement de la collecte Web Scraper fournie.
- Météo : extraction des tableaux de la page 8 des PDF ANACIM fournis.
Le scraping en direct dépend de la disponibilité et de la structure des sites sources.
