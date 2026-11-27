import glob
import os
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from bs4 import BeautifulSoup as bs
from requests import get

# ------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------
KOBO_URL = 'https://ee.kobotoolbox.org/x/qWuVShhT'
GOOGLE_FORM_URL = 'https://forms.gle/RKzXju7GWWJKN6FVA'
HEADERS = {'User-Agent': 'Mozilla/5.0'}
DATA_DIR = 'data'

st.set_page_config(page_title='MY BEST DATA APP', page_icon='📊', layout='wide')

# ------------------------------------------------------------------
# Style : fond turquoise texturé, barre latérale bleue, boutons gris
# ------------------------------------------------------------------
st.markdown('''<style>
[data-testid="stAppViewContainer"] {
    background-color: #0e8c9a;
    background-image:
        radial-gradient(ellipse at 75% 90%, rgba(0,200,215,0.55), transparent 55%),
        radial-gradient(ellipse at 10% 10%, rgba(0,60,80,0.60), transparent 60%),
        repeating-radial-gradient(circle at 30% 30%, rgba(255,255,255,0.025) 0 2px, rgba(0,0,0,0.025) 2px 4px);
}
[data-testid="stHeader"] {background: rgba(150,152,158,0.95);}
[data-testid="stSidebar"] {background-color: #7ab3e8;}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] p {color: #ffffff !important;}
[data-testid="stSidebar"] div[data-baseweb="select"] > div {background-color: #9a9ca2; color: white;}
[data-testid="stSidebar"] div[data-baseweb="select"] * {color: white;}
h1.app-title {text-align: center; color: #000000; font-weight: 800; font-family: Georgia, 'Source Serif Pro', serif;}
.app-text, .app-text li, .app-text p, .app-text b {color: #ffffff; font-family: Georgia, 'Source Serif Pro', serif;}
.app-text a {color: #1e88e5;}
h2.sect, h3.sect {color: #ffffff; text-align: center; font-family: Georgia, 'Source Serif Pro', serif;}
.stButton > button, .stDownloadButton > button, .stLinkButton > a {
    background-color: #9a9ca2; color: #ffffff; border: 0; border-radius: 6px;
    width: 100%; font-family: Georgia, 'Source Serif Pro', serif;}
.stButton > button:hover, .stDownloadButton > button:hover, .stLinkButton > a:hover {
    background-color: #b3b5ba; color: #ff4b4b;}
[data-testid="stMarkdownContainer"] p {color: #ffffff;}
</style>''', unsafe_allow_html=True)


# ------------------------------------------------------------------
# Utilitaires
# ------------------------------------------------------------------
def trouver_fichier(prefixe):
    """Cherche data/<prefixe>*.xlsx (tolère un '_' final dans le nom du fichier)."""
    for dossier in (DATA_DIR, '.'):
        trouves = sorted(glob.glob(os.path.join(dossier, prefixe + '*.xlsx')))
        if trouves:
            return trouves[0]
    return None


def lire_brut(prefixe):
    chemin = trouver_fichier(prefixe)
    if chemin is None:
        return None
    df = pd.read_excel(chemin)
    # on retire les colonnes techniques de Web Scraper
    return df.drop(columns=[c for c in df.columns if c.startswith('web_scraper')], errors='ignore')


def nombre(texte):
    """'CFA 2 300 000' / '700 000 F CFA' / '£26.08' -> nombre."""
    t = str(texte).replace('\xa0', ' ')
    t = re.sub(r'[^\d.,]', '', t.replace(' ', ''))
    t = t.replace(',', '') if t.count('.') <= 1 and ',' in t and '.' in t else t.replace(',', '.')
    try:
        return float(t)
    except ValueError:
        return None


def bloc_donnees(df, nom, key):
    """Dimension + tableau + bouton de téléchargement CSV (comme dans la vidéo)."""
    st.markdown('<h3 class="sect">Display data dimension</h3>', unsafe_allow_html=True)
    st.markdown('Data dimension: ' + str(df.shape[0]) + ' rows and ' + str(df.shape[1]) + ' columns.')
    st.dataframe(df)
    st.download_button('Download data as CSV', df.to_csv(index=False).encode('utf-8'),
                       file_name=nom + '.csv', mime='text/csv', key='dl_' + key)


# ------------------------------------------------------------------
# Scraping BeautifulSoup sur plusieurs pages
# ------------------------------------------------------------------
def scrape_vehicules(nb_pages):
    lignes = []
    for p in range(1, nb_pages + 1):
        soup = bs(get(f'https://www.gaaraas.com/fr/users/dakar-auto?page={p}', headers=HEADERS).content, 'html.parser')
        cartes = soup.find_all('a', 'common-ad-card')
        if not cartes:
            break
        for c in cartes:
            try:
                titre = c.find('h4').text.strip().split()
                lignes.append({
                    'marque': titre[1], 'modele': ' '.join(titre[2:]), 'annee': titre[0],
                    'prix': c.find('span', 'price-wrap').text.strip(),
                    'kilometrage': c.find('div', 'ad-vehicle-mileage').text.strip(),
                    'boite_vitesses': c.find('div', 'transmission').text.strip(),
                    'region': c.find('div', 'location').text.strip()})
            except Exception:
                pass
    return pd.DataFrame(lignes)


def scrape_motos(nb_pages):
    lignes = []
    for p in range(1, nb_pages + 1):
        soup = bs(get(f'https://dakar-auto.com/senegal/motos-and-scooters-3?page={p}', headers=HEADERS).content, 'html.parser')
        cartes = soup.find_all('div', 'listing-card')
        if not cartes:
            break
        for c in cartes:
            try:
                lignes.append({
                    'marque': c.find('h2', 'listing-card__header__title').text.strip(),
                    'type': ' '.join(c.find('h4', 'listing-card__header__category').text.split()),
                    'prix': c.find('h3', 'listing-card__header__price').text.strip(),
                    'localisation': ' '.join(c.find('div', 'entry-zone-address').text.split()),
                    'attributs': ' | '.join(li.text.strip() for li in c.find_all('li', 'listing-card__attribute')),
                    'date': c.find('p', 'time').text.strip(),
                    'proprietaire': c.find('p', 'time-author').text.strip()})
            except Exception:
                pass
    return pd.DataFrame(lignes)


def scrape_livres(nb_pages):
    lignes = []
    for p in range(1, nb_pages + 1):
        soup = bs(get(f'https://books.toscrape.com/catalogue/page-{p}.html', headers=HEADERS).content, 'html.parser')
        cartes = soup.find_all('li', 'col-xs-6 col-sm-4 col-md-3 col-lg-3')
        if not cartes:
            break
        for c in cartes:
            try:
                lignes.append({
                    'titre': c.h3.a['title'],
                    'prix': c.find('p', 'price_color').text,
                    'disponibilite': c.find('p', 'instock availability').text.strip(),
                    'note': c.find('p', 'star-rating')['class'][1]})
            except Exception:
                pass
    return pd.DataFrame(lignes)


# ------------------------------------------------------------------
# Nettoyage des données brutes (pour le dashboard)
# ------------------------------------------------------------------
@st.cache_data
def vehicules_propres():
    df = lire_brut('gaaraas')
    if df is None:
        return None
    t = df['titre'].astype(str).str.split()
    df['annee'] = pd.to_numeric(t.str[0], errors='coerce')
    df['marque'] = t.str[1]
    df['modele'] = t.str[2:].str.join(' ')
    df['prix'] = df['prix'].map(nombre)
    df['kilometrage'] = df['kilometrage'].astype(str).str.replace('Kilométrage', '').map(nombre)
    return df.drop(columns=['titre']).dropna(subset=['prix', 'annee']).drop_duplicates()


@st.cache_data
def motos_propres():
    df = lire_brut('dakar_auto_motos')
    if df is None:
        return None
    df = df.drop(columns=[c for c in ['image1'] if c in df.columns])
    df['type'] = df['type'].astype(str).str.split().str.join(' ')
    df['categorie'] = df['type'].str.split().str[0]
    df['etat'] = df['type'].str.split().str[-1]
    df['prix'] = df['prix'].map(nombre)
    df['localisation'] = df['localisation'].astype(str).str.split().str.join(' ')
    return df.dropna(subset=['prix']).drop_duplicates()


@st.cache_data
def livres_propres():
    df = lire_brut('books_toscrape')
    if df is None:
        return None
    df = df[[c for c in ['titre', 'prix', 'disponibilite', 'note', 'categorie'] if c in df.columns]].copy()
    df['prix'] = df['prix'].map(nombre)
    ordre = {'One': 1, 'Two': 2, 'Three': 3, 'Four': 4, 'Five': 5}
    df['note'] = df['note'].astype(str).str.replace('star-rating ', '').map(ordre)
    return df.dropna(subset=['prix']).drop_duplicates()


def figure(titre, couleur=None):
    fig, ax = plt.subplots(figsize=(5, 3.4))
    ax.set_title(titre, fontsize=9)
    return fig, ax


# ------------------------------------------------------------------
# Barre latérale
# ------------------------------------------------------------------
st.sidebar.header('User Input Features')
pages = st.sidebar.selectbox('Pages indexes', list(range(1, 120)), index=1)
option = st.sidebar.selectbox('Options', ['Scrape data using beautifulSoup', 'Download scraped data',
                                          'Dashbord of the data', 'Evaluate the App'])

# ------------------------------------------------------------------
# En-tête commun
# ------------------------------------------------------------------
st.markdown('<h1 class="app-title">MY BEST DATA APP</h1>', unsafe_allow_html=True)
st.markdown('''<div class="app-text">
<p>This app performs webscraping of data from dakar-auto over multiples pages. And we can also
download scraped data from the app directly without scraping them.</p>
<ul>
<li><b>Python libraries:</b> base64, pandas, streamlit, requests, bs4</li>
<li><b>Data source:</b> <a href="https://www.gaaraas.com/fr/users/dakar-auto">Gaaraas</a> –
<a href="https://dakar-auto.com/senegal/motos-and-scooters-3">Dakar-Auto</a> –
<a href="https://books.toscrape.com/">Books to Scrape</a>.</li>
</ul></div>''', unsafe_allow_html=True)

# ------------------------------------------------------------------
# 1. Scraper
# ------------------------------------------------------------------
if option == 'Scrape data using beautifulSoup':
    _, c1, _ = st.columns([1, 2, 1])
    with c1:
        b_veh = st.button('Vehicles data', key='s_veh')
        b_mot = st.button('Motocycle data', key='s_mot')
        b_liv = st.button('Books data', key='s_liv')
    for clic, nom, fonction in [(b_veh, 'vehicles', scrape_vehicules),
                                (b_mot, 'motocycles', scrape_motos),
                                (b_liv, 'books', scrape_livres)]:
        if clic:
            with st.spinner('Scraping en cours...'):
                try:
                    df = fonction(pages)
                except Exception as e:
                    df = pd.DataFrame()
                    st.error('Erreur pendant le scraping : ' + str(e))
            if df.shape[0] == 0:
                st.warning('Aucune donnée récupérée.')
            else:
                bloc_donnees(df, nom + '_scraped', 's_' + nom)

# ------------------------------------------------------------------
# 2. Télécharger les données brutes déjà scrapées (Web Scraper)
# ------------------------------------------------------------------
elif option == 'Download scraped data':
    _, c1, _ = st.columns([1, 2, 1])
    with c1:
        b_veh = st.button('Vehicles data', key='d_veh')
        b_mot = st.button('Motocycles data', key='d_mot')
        b_liv = st.button('Books data', key='d_liv')
    for clic, nom, prefixe in [(b_veh, 'vehicles', 'gaaraas'),
                               (b_mot, 'motocycles', 'dakar_auto_motos'),
                               (b_liv, 'books', 'books_toscrape')]:
        if clic:
            df = lire_brut(prefixe)
            if df is None:
                st.warning('Fichier introuvable : ' + DATA_DIR + '/' + prefixe + '*.xlsx')
            else:
                bloc_donnees(df, nom + '_raw', 'd_' + nom)

# ------------------------------------------------------------------
# 3. Dashboard
# ------------------------------------------------------------------
elif option == 'Dashbord of the data':
    veh, mot, liv = vehicules_propres(), motos_propres(), livres_propres()
    if veh is None and mot is None and liv is None:
        st.warning('Aucun fichier de données trouvé dans le dossier ' + DATA_DIR + '/')
    else:
        col1, col2 = st.columns(2)
        if veh is not None:
            fig, ax = figure('Cinq marques de véhicules les plus vendues')
            veh['marque'].value_counts().head(5).plot(kind='bar', ax=ax, color='#86a07c')
            ax.set_xlabel('marque'); ax.set_ylabel("nombre d'annonces"); plt.setp(ax.get_xticklabels(), rotation=0, fontsize=7)
            fig.tight_layout(); col1.pyplot(fig)
        if mot is not None:
            fig, ax = figure('Cinq marques de motos les plus vendues')
            mot['marque'].value_counts().head(5).plot(kind='bar', ax=ax, color='#a9cdee')
            ax.set_xlabel('marque'); ax.set_ylabel("nombre d'annonces"); plt.setp(ax.get_xticklabels(), rotation=0, fontsize=7)
            fig.tight_layout(); col2.pyplot(fig)

        col3, col4 = st.columns(2)
        if veh is not None:
            fig, ax = figure('Variation du prix selon les années des véhicules')
            veh.groupby('annee')['prix'].mean().plot(ax=ax, color='#2f7482', marker='o', markersize=3)
            ax.set_xlabel('année'); ax.set_ylabel('prix moyen (FCFA)')
            fig.tight_layout(); col3.pyplot(fig)
        if mot is not None:
            fig, ax = figure('Prix moyen des motos selon la catégorie et l\'état')
            mot.groupby(['categorie', 'etat'])['prix'].mean().unstack().plot(kind='bar', ax=ax)
            ax.set_xlabel('catégorie'); ax.set_ylabel('prix moyen (FCFA)'); plt.setp(ax.get_xticklabels(), rotation=0)
            fig.tight_layout(); col4.pyplot(fig)

        if liv is not None:
            col5, col6 = st.columns(2)
            fig, ax = figure('Nombre de livres par note')
            liv['note'].value_counts().sort_index().plot(kind='bar', ax=ax, color='#d9a441')
            ax.set_xlabel('note'); plt.setp(ax.get_xticklabels(), rotation=0)
            fig.tight_layout(); col5.pyplot(fig)
            if 'categorie' in liv.columns:
                fig, ax = figure('Prix moyen des livres par catégorie (10 plus chères)')
                liv.groupby('categorie')['prix'].mean().sort_values(ascending=False).head(10).plot(kind='barh', ax=ax, color='#b56576')
                ax.invert_yaxis(); ax.set_xlabel('prix moyen (£)'); plt.setp(ax.get_yticklabels(), fontsize=7)
                fig.tight_layout(); col6.pyplot(fig)

        for titre, df, nom in [('Vehicles data', veh, 'vehicles_clean'), ('Motocycles data', mot, 'motocycles_clean'),
                               ('Books data', liv, 'books_clean')]:
            if df is not None:
                with st.expander(titre + ' (cleaned)'):
                    bloc_donnees(df, nom, 'c_' + nom)

# ------------------------------------------------------------------
# 4. Évaluation
# ------------------------------------------------------------------
else:
    st.markdown('<h2 class="sect">Give your Feedback</h2>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    c1.link_button('Kobo Evaluation Form', KOBO_URL)
    c2.link_button('Google Forms Evaluation', GOOGLE_FORM_URL)
