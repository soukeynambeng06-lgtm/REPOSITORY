import os
import sqlite3
import streamlit as st
import pandas as pd
from requests import get                 # récupérer le contenu de la page
from bs4 import BeautifulSoup as bs      # s'assurer que le contenu est dans un objet beautifulsoup

# Liens des deux formulaires d'évaluation
KOBO_URL = 'https://ee.kobotoolbox.org/x/qWuVShhT'
GOOGLE_FORM_URL = 'https://forms.gle/RKzXju7GWWJKN6FVA'
# Lien d'intégration Google Forms : formulaire > Envoyer > icône <> > copier l'adresse après src=
GOOGLE_FORM_EMBED_URL = ''

HEADERS = {'User-Agent': 'Mozilla/5.0'}

st.set_page_config(page_title = 'MY DATA APP', page_icon = '📊', layout = 'wide')

# ---------- Style (CSS dans st.markdown, comme pour les boutons du cours) ----------
st.markdown('''<style>
.hero {padding: 28px 34px; border-radius: 18px; background: linear-gradient(115deg, #1c3a46, #2f7482);
       color: white; margin-bottom: 22px;}
.hero h1 {margin: 0; font-size: 2.3rem; color: white; letter-spacing: 1px;}
.hero p {margin: 6px 0 0 0; color: #d9eef1; font-size: 1.02rem;}
.card {background: white; border-radius: 14px; padding: 16px 18px; border-left: 6px solid #2f7482;
       box-shadow: 0 3px 10px rgba(0,0,0,0.10); margin-bottom: 14px;}
.card .label {font-size: 0.85rem; color: #55707a;}
.card .value {font-size: 1.8rem; font-weight: bold; color: #1c3a46;}
.step {background: rgba(255,255,255,0.65); border-radius: 14px; padding: 14px 18px;}
.titre {font-size: 1.5rem; font-weight: bold; color: #1c3a46; margin: 6px 0 10px 0;}
.stButton>button, .stDownloadButton>button {background-color: #1c3a46; color: white; border-radius: 10px;
       font-weight: bold; border: 0;}
.stButton>button:hover, .stDownloadButton>button:hover {background-color: #2f7482; color: white;}
[data-testid="stSidebar"] * {color: #f3fbfc;}
</style>''', unsafe_allow_html=True)


def carte(label, valeur):
    return '<div class="card"><div class="label">' + label + '</div><div class="value">' + valeur + '</div></div>'


# ---------- Fonctions de scraping (BeautifulSoup, comme en cours) : plusieurs pages ----------
def scrape_books(nb_pages):
    df = pd.DataFrame()
    for index_page in range(1, nb_pages + 1):
        url = f'https://books.toscrape.com/catalogue/page-{index_page}.html'
        page_source = get(url, headers = HEADERS)
        soup_page = bs(page_source.content, 'html.parser')
        containers = soup_page.find_all('li', 'col-xs-6 col-sm-4 col-md-3 col-lg-3')
        if len(containers) == 0:
            break
        data = []
        for container in containers:
            try:
                dic = {
                    'titre': container.h3.a['title'],
                    'prix': container.find('p', 'price_color').text,
                    'disponibilite': container.find('p', 'instock availability').text.strip(),
                    'note': container.find('p', 'star-rating')['class'][1]
                }
                data.append(dic)
            except:
                pass
        DF = pd.DataFrame(data)
        df = pd.concat([df, DF], axis = 0).reset_index(drop = True)
    return df


def scrape_gaaraas(nb_pages):
    df = pd.DataFrame()
    for index_page in range(1, nb_pages + 1):
        url = f'https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}'
        page_source = get(url, headers = HEADERS)
        soup_page = bs(page_source.content, 'html.parser')
        containers = soup_page.find_all('a', 'common-ad-card')
        if len(containers) == 0:
            break
        data = []
        for container in containers:
            try:
                titre = container.find('h4').text.strip()
                dic = {
                    'marque': titre.split()[1],
                    'modele': ' '.join(titre.split()[2:]),
                    'annee': titre.split()[0],
                    'prix': container.find('span', 'price-wrap').text.strip(),
                    'kilometrage': container.find('div', 'ad-vehicle-mileage').text.strip(),
                    'boite_vitesses': container.find('div', 'transmission').text.strip(),
                    'region': container.find('div', 'location').text.strip()
                }
                data.append(dic)
            except:
                pass
        DF = pd.DataFrame(data)
        df = pd.concat([df, DF], axis = 0).reset_index(drop = True)
    return df


def scrape_motos(nb_pages):
    df = pd.DataFrame()
    for index_page in range(1, nb_pages + 1):
        url = f'https://dakar-auto.com/senegal/motos-and-scooters-3?page={index_page}'
        page_source = get(url, headers = HEADERS)
        soup_page = bs(page_source.content, 'html.parser')
        containers = soup_page.find_all('div', 'listing-card')
        if len(containers) == 0:
            break
        data = []
        for container in containers:
            try:
                dic = {
                    'marque': container.find('h2', 'listing-card__header__title').text.strip(),
                    'type': container.find('h4', 'listing-card__header__category').text.strip(),
                    'prix': container.find('h3', 'listing-card__header__price').text.strip(),
                    'localisation': container.find('div', 'entry-zone-address').text.strip(),
                    'attributs': ' | '.join([li.text.strip() for li in container.find_all('li', 'listing-card__attribute')]),
                    'date': container.find('p', 'time').text.strip(),
                    'proprietaire': container.find('p', 'time-author').text.strip()
                }
                data.append(dic)
            except:
                pass
        DF = pd.DataFrame(data)
        df = pd.concat([df, DF], axis = 0).reset_index(drop = True)
    return df


# Lire une table de la base SQL (retourne None si la base ou la table n'existe pas)
def lire_table(table):
    if not os.path.exists('data/Projet.db'):
        return None
    conn = sqlite3.connect('data/Projet.db')
    try:
        df = pd.read_sql_query('SELECT * FROM ' + table, conn)
    except:
        df = None
    conn.close()
    return df


# Fonction de loading des données
def load_(dataframe, title, key) :
    if st.button(title, key):
        st.write('Data dimension: ' + str(dataframe.shape[0]) + ' rows and ' + str(dataframe.shape[1]) + ' columns.')
        st.dataframe(dataframe)


# ---------- En-tête et menu ----------
st.markdown('''<div class="hero"><h1>📊 MY DATA APP</h1>
<p>Scraper · Télécharger · Visualiser les données : livres, voitures, motos et météo au Sénégal</p></div>''',
            unsafe_allow_html = True)

st.sidebar.markdown('## MY DATA APP')
st.sidebar.write('Projet Data Collection')
menu = st.sidebar.radio('Menu', ['🏠 Accueil', '🔍 Scraper des données', '⬇️ Télécharger les données brutes',
                                 '📈 Dashboard des données nettoyées', "📝 Évaluer l'application"])

# 0. Accueil
if menu == '🏠 Accueil':
    st.markdown('<div class="titre">Bienvenue</div>', unsafe_allow_html = True)
    st.write("Cette application permet de scraper, télécharger et visualiser des données issues de quatre sources : "
             "[Books to Scrape](https://books.toscrape.com/), [Gaaraas](https://www.gaaraas.com/), "
             "[Dakar-Auto](https://dakar-auto.com/) et les bulletins météo de l'ANACIM.")
    noms = {'📚 Livres': 'Books_table', '🚗 Voitures': 'Gaaraas_table', '🏍️ Motos': 'Motos_table', '🌦️ Météo': 'Meteo_table'}
    colonnes = st.columns(4)
    for colonne, (nom, table) in zip(colonnes, noms.items()):
        df = lire_table(table)
        colonne.markdown(carte(nom, str(df.shape[0]) if df is not None else '-') , unsafe_allow_html = True)
    st.caption('Nombre de lignes de données nettoyées dans la base SQL.')
    st.markdown('<div class="titre">Comment ça marche ?</div>', unsafe_allow_html = True)
    a, b, c = st.columns(3)
    a.markdown('<div class="step"><b>1 · Scraper</b><br>Choisir une source et un nombre de pages, puis lancer la collecte.</div>', unsafe_allow_html = True)
    b.markdown('<div class="step"><b>2 · Télécharger</b><br>Récupérer les données brutes, non nettoyées.</div>', unsafe_allow_html = True)
    c.markdown('<div class="step"><b>3 · Visualiser</b><br>Explorer les données nettoyées dans un dashboard.</div>', unsafe_allow_html = True)

# 1. Scraper des données sur plusieurs pages
elif menu == '🔍 Scraper des données':
    st.markdown('<div class="titre">Scraper des données sur plusieurs pages</div>', unsafe_allow_html = True)
    source = st.selectbox('Source à scraper', ['Books to Scrape', 'Gaaraas', 'Dakar-Auto motos et scooters'])
    nb_pages = st.number_input('Nombre de pages à scraper', min_value = 1, max_value = 50, value = 3)
    if st.button('Scraper', key = 'scraper'):
        if source == 'Books to Scrape':
            df = scrape_books(nb_pages)
        elif source == 'Gaaraas':
            df = scrape_gaaraas(nb_pages)
        else:
            df = scrape_motos(nb_pages)
        if df.shape[0] == 0:
            st.warning('Aucune donnée récupérée pour cette source.')
        else:
            st.write('Data dimension: ' + str(df.shape[0]) + ' rows and ' + str(df.shape[1]) + ' columns.')
            st.dataframe(df)

# 2. Télécharger les données brutes (non nettoyées)
elif menu == '⬇️ Télécharger les données brutes':
    st.markdown('<div class="titre">Données brutes (non nettoyées)</div>', unsafe_allow_html = True)
    fichiers = {'Books to Scrape': 'data/books_toscrape.xlsx',
                'Gaaraas': 'data/gaaraas.xlsx',
                'Dakar-Auto motos et scooters': 'data/dakar_auto_motos.xlsx'}
    sources = {}
    for nom, chemin in fichiers.items():
        if os.path.exists(chemin):
            sources[nom] = pd.read_excel(chemin)
        else:
            st.warning('Fichier introuvable : ' + chemin)
    # bulletins météo : table brute de la base SQL
    df_bulletins = lire_table('Meteo_brut_table')
    if df_bulletins is not None:
        sources['Bulletins météo'] = df_bulletins
    else:
        st.warning('Table Meteo_brut_table introuvable dans data/Projet.db')

    for i, (nom, df) in enumerate(sources.items()):
        st.markdown(carte(nom, str(df.shape[0]) + ' lignes · ' + str(df.shape[1]) + ' colonnes'), unsafe_allow_html = True)
        load_(df, 'Afficher ' + nom, str(i))
        st.download_button('Télécharger ' + nom + ' (csv)', df.to_csv(index = False).encode('utf-8'),
                           file_name = nom.replace(' ', '_') + '.csv', mime = 'text/csv', key = 'dl' + str(i))

# 3. Dashboard des données nettoyées (Selenium, stockées dans la base SQL)
elif menu == '📈 Dashboard des données nettoyées':
    st.markdown('<div class="titre">Dashboard des données nettoyées</div>', unsafe_allow_html = True)
    source = st.selectbox('Source de données', ['Books to Scrape', 'Gaaraas', 'Dakar-Auto motos et scooters', 'Bulletins météo'])
    tables = {'Books to Scrape': 'Books_table', 'Gaaraas': 'Gaaraas_table',
              'Dakar-Auto motos et scooters': 'Motos_table', 'Bulletins météo': 'Meteo_table'}

    df = lire_table(tables[source])
    if df is None:
        st.warning('Table ' + tables[source] + ' introuvable : vérifie que data/Projet.db est bien dans le dépôt.')
    else:
        k1, k2, k3 = st.columns(3)
        k1.markdown(carte('Lignes', str(df.shape[0])), unsafe_allow_html = True)
        k2.markdown(carte('Colonnes', str(df.shape[1])), unsafe_allow_html = True)
        k3.markdown(carte('Valeurs manquantes', str(int(df.isnull().sum().sum()))), unsafe_allow_html = True)
        st.dataframe(df)

        g1, g2 = st.columns(2)
        if source == 'Books to Scrape':
            g1.write('Nombre de livres par note')
            g1.bar_chart(df['note'].value_counts().sort_index())
            g2.write('Prix moyen par catégorie (10 plus chères)')
            g2.bar_chart(df.groupby('categorie')['prix'].mean().sort_values(ascending = False).head(10))
        elif source == 'Gaaraas':
            g1.write("Nombre d'annonces par marque (10 premières)")
            g1.bar_chart(df['marque'].value_counts().head(10))
            g2.write('Prix moyen par année')
            g2.bar_chart(df.groupby('annee')['prix'].mean())
        elif source == 'Dakar-Auto motos et scooters':
            g1.write("Nombre d'annonces par localisation (10 premières)")
            g1.bar_chart(df['localisation'].value_counts().head(10))
            g2.write('Prix moyen par type (10 plus chers)')
            g2.bar_chart(df.groupby('type')['prix'].mean().sort_values(ascending = False).head(10))
        else:
            df['periode'] = df['annee'].astype(str) + '-' + df['mois'].astype(str).str.zfill(2)
            g1.write('Températures moyennes par mois')
            g1.line_chart(df.groupby('periode')[['tmax_maxmax', 'tmin_minmin']].mean())
            g2.write('Température maximale moyenne par station')
            g2.bar_chart(df.groupby('station')['tmax_maxmax'].mean().sort_values(ascending = False))

# 4. Formulaires d'évaluation (affichés dans l'application)
else:
    st.markdown("<div class='titre'>Évaluer l'application</div>", unsafe_allow_html = True)
    formulaire = st.selectbox('Choisir le formulaire', ['Kobo', 'Google Forms'])
    if formulaire == 'Kobo':
        st.iframe(KOBO_URL, height = 900)
        st.markdown('[Ouvrir le formulaire Kobo dans un nouvel onglet](' + KOBO_URL + ')')
    else:
        if GOOGLE_FORM_EMBED_URL != '':
            st.iframe(GOOGLE_FORM_EMBED_URL, height = 900)
        st.markdown('[Ouvrir le formulaire Google Forms dans un nouvel onglet](' + GOOGLE_FORM_URL + ')')
