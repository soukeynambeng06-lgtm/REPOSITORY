from pathlib import Path
import io, re, sqlite3, zipfile, time, base64
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "Projet.db"
PDF_DIR = DATA_DIR / "bulletins_anacim"
KOBO_URL = "https://ee.kobotoolbox.org/x/qWuVShhT"
GOOGLE_FORM_URL = "https://forms.gle/RKzXju7GWWJKN6FVA"
APP_URL = ""  # Ajouter ici l'URL publique Streamlit pour le bouton de retour.

st.set_page_config(page_title="MY DATA APP | Collecte et analyse", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

# ----------------------------- Identité visuelle ----------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Georgia:wght@400;700&display=swap');
.stApp {background-color:#087f88;background-image:radial-gradient(circle at 20% 20%,#ffffff12 1px,transparent 1px),linear-gradient(120deg,#087c87,#0b9b9b);background-size:9px 9px,cover;color:#071f25;}
[data-testid="stSidebar"] {background:#78b4e5;}
[data-testid="stSidebar"] * {color:#102c3c !important;}
[data-testid="stSidebar"] [data-baseweb="select"] > div {background:#d6e8f3;border-radius:8px;}
.main .block-container {max-width:1200px;padding-top:3rem;}
.home-title {text-align:center;font-family:Georgia,serif;font-size:2.1rem;font-weight:bold;color:#001c22;margin:0 0 28px;}
.home-copy {max-width:850px;margin:0 auto 22px;font-family:Georgia,serif;font-size:1.08rem;color:#061f25;line-height:1.8;}
.section-title {font-family:Georgia,serif;font-weight:700;color:#06252b;font-size:1.8rem;margin:20px 0 14px;}
.metric-card,.info-card {background:#e3f0f2;border:1px solid #8ab9c0;border-radius:10px;padding:16px;margin:8px 0;color:#082a30;}
.metric-label {font-size:.85rem;color:#31545a}.metric-value {font-size:1.7rem;font-weight:bold;color:#082a30;}
.stButton>button,.stDownloadButton>button,.stLinkButton>a {border-radius:8px;border:1px solid #7aaeb5;background:#a8d2d8;color:#08252a;font-weight:600;min-height:2.5rem;}
.stButton>button:hover,.stDownloadButton>button:hover,.stLinkButton>a:hover {background:#c4e4e7;color:#08252a;border-color:#477e86;}
[data-testid="stDataFrame"] {border:1px solid #80afb5;border-radius:8px;overflow:hidden;}
[data-testid="stMetric"] {background:#dcecef;padding:12px;border-radius:8px;}
</style>
""", unsafe_allow_html=True)

SOURCES = {
    "Livres — Books to Scrape": {"table":"Books_table","clean":"books_nettoyees.csv","raw":["books_toscrape .xlsx","books_toscrape.xlsx"],"icon":"📚"},
    "Voitures — Gaaraas": {"table":"Gaaraas_table","clean":"gaaraas_nettoyees.csv","raw":["gaaraas .xlsx","gaaraas.xlsx"],"icon":"🚗"},
    "Motos — Dakar-Auto": {"table":"Motos_table","clean":"motos_nettoyees.csv","raw":["dakar_auto_motos.xlsx"],"icon":"🏍️"},
    "Météo — Bulletins ANACIM": {"table":"Meteo_table","clean":"meteo_nettoyees.csv","raw":[],"icon":"🌦️"},
}

def trouver_fichier(candidats):
    for nom in candidats:
        p=DATA_DIR/nom
        if p.exists(): return p
    noms={re.sub(r"\s+","",n).lower() for n in candidats}
    for p in DATA_DIR.glob("*.xlsx"):
        if re.sub(r"\s+","",p.name).lower() in noms: return p
    return None

def lire_donnees_nettoyees(source):
    info=SOURCES[source]
    if DB_PATH.exists():
        try:
            with sqlite3.connect(DB_PATH) as conn:
                tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if info["table"] in tables:
                    return pd.read_sql_query(f'SELECT * FROM "{info["table"]}"',conn)
        except Exception as exc:
            st.warning(f"Lecture de la base de données impossible : {exc}")
    csv=DATA_DIR/info["clean"]
    if csv.exists():
        try: return pd.read_csv(csv)
        except Exception: pass
    return pd.DataFrame()

def lire_donnees_brutes(source):
    p=trouver_fichier(SOURCES[source]["raw"])
    if p:
        try: return pd.read_excel(p),p
        except Exception: return pd.DataFrame(),p
    return pd.DataFrame(),None

def enregistrer_table(df,table):
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql(table,conn,if_exists="replace",index=False)

# ----------------------------- Selenium uniquement pour le scraping web -----
def creer_navigateur():
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        options=Options()
        for arg in ["--headless=new","--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--window-size=1440,1000"]:
            options.add_argument(arg)
        return webdriver.Chrome(options=options)
    except Exception as exc:
        raise RuntimeError("Impossible de démarrer Chrome avec Selenium. Vérifie Chrome/Chromium et Selenium. Détail : "+str(exc))

def scraper_livres(nb_pages):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    driver=creer_navigateur(); lignes=[]
    try:
        for page in range(1,nb_pages+1):
            driver.get(f"https://books.toscrape.com/catalogue/page-{page}.html")
            try: WebDriverWait(driver,10).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR,"article.product_pod")))
            except Exception: break
            for carte in driver.find_elements(By.CSS_SELECTOR,"article.product_pod"):
                try:
                    lignes.append({
                        "titre":carte.find_element(By.CSS_SELECTOR,"h3 a").get_attribute("title"),
                        "prix":carte.find_element(By.CSS_SELECTOR,".price_color").text,
                        "disponibilite":carte.find_element(By.CSS_SELECTOR,".availability").text.strip(),
                        "note":carte.find_element(By.CSS_SELECTOR,"p.star-rating").get_attribute("class").split()[-1],
                        "page":page})
                except Exception: continue
    finally: driver.quit()
    return pd.DataFrame(lignes)

def scraper_gaaraas(nb_pages):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    driver=creer_navigateur(); lignes=[]
    try:
        for page in range(1,nb_pages+1):
            driver.get(f"https://www.gaaraas.com/fr/users/dakar-auto?page={page}")
            try: WebDriverWait(driver,12).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR,"a.common-ad-card")))
            except Exception: break
            for carte in driver.find_elements(By.CSS_SELECTOR,"a.common-ad-card"):
                try:
                    titre=carte.find_element(By.CSS_SELECTOR,"h4").text.strip()
                    morceaux=titre.split()
                    lignes.append({"titre":titre,"annee":morceaux[0] if morceaux else "",
                        "marque":morceaux[1] if len(morceaux)>1 else "",
                        "modele":" ".join(morceaux[2:]),
                        "prix":carte.find_element(By.CSS_SELECTOR,"span.price-wrap").text.strip(),
                        "kilometrage":carte.find_element(By.CSS_SELECTOR,"div.ad-vehicle-mileage").text.strip(),
                        "boite_vitesses":carte.find_element(By.CSS_SELECTOR,"div.transmission").text.strip(),
                        "region":carte.find_element(By.CSS_SELECTOR,"div.location").text.strip()})
                except Exception: continue
    finally: driver.quit()
    return pd.DataFrame(lignes)

def scraper_motos(nb_pages):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    driver=creer_navigateur(); lignes=[]
    try:
        for page in range(1,nb_pages+1):
            driver.get(f"https://dakar-auto.com/senegal/motos-and-scooters-3?page={page}")
            try: WebDriverWait(driver,12).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR,"div.listing-card")))
            except Exception: break
            for carte in driver.find_elements(By.CSS_SELECTOR,"div.listing-card"):
                try:
                    def texte(css):
                        try: return carte.find_element(By.CSS_SELECTOR,css).text.strip()
                        except Exception: return ""
                    lignes.append({"marque":texte("h2.listing-card__header__title"),
                        "type":texte("h4.listing-card__header__category"),
                        "prix":texte("h3.listing-card__header__price"),
                        "localisation":texte("div.entry-zone-address"),
                        "attributs":" | ".join(x.text.strip() for x in carte.find_elements(By.CSS_SELECTOR,"li.listing-card__attribute")),
                        "date":texte("p.time"),"proprietaire":texte("p.time-author")})
                except Exception: continue
    finally: driver.quit()
    return pd.DataFrame(lignes)

# ----------------------------- Bulletins ANACIM ------------------------------
def lister_bulletins():
    return sorted(PDF_DIR.rglob("*.pdf")) if PDF_DIR.exists() else []

def extraire_donnees_meteo():
    # Les bulletins sont des documents PDF : lecture tabulaire avec pdfplumber.
    import pdfplumber
    mois={"janvier":1,"fevrier":2,"février":2,"mars":3,"avril":4,"mai":5,"juin":6,
          "juillet":7,"aout":8,"août":8,"septembre":9,"octobre":10,"novembre":11,"decembre":12,"décembre":12}
    lignes=[]
    for pdf in lister_bulletins():
        annee=re.search(r"Bulletins_(\d{4})",str(pdf),re.I)
        m=re.search(r"climato_(.+?)\.pdf$",pdf.name,re.I)
        if not annee or not m: continue
        num_mois=mois.get(m.group(1).lower())
        if not num_mois: continue
        try:
            with pdfplumber.open(pdf) as doc:
                page_index=7 if len(doc.pages)>7 else len(doc.pages)-1
                tables=doc.pages[page_index].extract_tables()
            if not tables or not tables[0]: continue
            table=tables[0]
            for row in table[2:]:
                if not row or not row[0]: continue
                station=str(row[0]).strip()
                if station.lower() in ("station","stations"): continue
                valeurs=[]
                for val in row[1:5]:
                    try: valeurs.append(float(str(val).replace(" ","").replace(",", ".")))
                    except Exception: valeurs.append(None)
                if len(valeurs)==4:
                    lignes.append({"station":station,"tmax_maxmax":valeurs[0],"tmax_minmax":valeurs[1],
                        "tmin_maxmin":valeurs[2],"tmin_minmin":valeurs[3],
                        "annee":int(annee.group(1)),"mois":num_mois})
        except Exception: continue
    df=pd.DataFrame(lignes)
    if not df.empty: df=df.drop_duplicates().reset_index(drop=True)
    return df

def carte_indicateur(label,valeur):
    return f"<div class='metric-card'><div class='metric-label'>{label}</div><div class='metric-value'>{valeur}</div></div>"

# ----------------------------- Navigation façon vidéo de référence --------
with st.sidebar:
    st.markdown("### Fonctionnalités")
    st.caption("Paramètres de collecte")
    pages=st.number_input("Nombre de pages",min_value=1,max_value=100,value=3,step=1)
    options_menu=["Accueil","Scraper des données","Télécharger les données brutes","Tableau de bord des données nettoyées","Bulletins météo ANACIM","Évaluer l'application"]
    choix=st.selectbox("Options",options_menu,index=0)
    st.markdown("---")
    st.caption("MY DATA APP · Projet Data Collection")
menu=choix

# -------------------------------- Accueil -----------------------------------
if menu=="Accueil":
    st.markdown("<div class='home-title'>MY DATA APP</div>",unsafe_allow_html=True)
    st.markdown("<div class='home-copy'>Bienvenue sur notre application de collecte et d'analyse des données. Cette plateforme permet de collecter, télécharger et visualiser des données sur les livres, les voitures, les motos et les bulletins météorologiques de l'ANACIM.<ul><li><b>Bibliothèques Python :</b> pandas, Streamlit, Selenium, SQLite3 et pdfplumber.</li><li><b>Sources de données :</b> Books to Scrape, Gaaraas, Dakar-Auto et bulletins météo ANACIM.</li></ul></div>",unsafe_allow_html=True)
    cols=st.columns(4)
    for col,(nom,info) in zip(cols,SOURCES.items()):
        df=lire_donnees_nettoyees(nom)
        with col: st.markdown(carte_indicateur(f"{info['icon']} {nom.split('—')[0].strip()}","—" if df.empty else f"{len(df):,}"),unsafe_allow_html=True)
    st.caption("Nombre d'observations nettoyées disponibles dans la base ou les fichiers CSV.")
    st.markdown("<div class='section-title'>Comment utiliser l'application ?</div>",unsafe_allow_html=True)
    a,b,c=st.columns(3)
    a.info("**01 · Collecter**\n\nChoisir une ressource et lancer la collecte web avec Selenium.")
    b.info("**02 · Télécharger**\n\nRécupérer les exports bruts et les bulletins PDF de l'ANACIM.")
    c.info("**03 · Analyser**\n\nConsulter les tableaux, les indicateurs et les graphiques des données nettoyées.")

# ------------------------------ Scraping ------------------------------------
elif menu=="Scraper des données":
    st.markdown("<div class='section-title'>Collecte des données avec Selenium</div>",unsafe_allow_html=True)
    st.write("Sélectionne une ressource web. La collecte des livres, voitures et motos est réalisée avec Selenium (navigateur Chrome).")
    source=st.selectbox("Ressource à scraper",list(SOURCES.keys())[:3],format_func=lambda x:f"{SOURCES[x]['icon']}  {x}")
    # Le nombre de pages est choisi dans le panneau latéral, comme dans la vidéo.
    if st.button("▶ Lancer le scraping Selenium",use_container_width=True):
        try:
            with st.spinner("Selenium ouvre le navigateur et collecte les annonces…"):
                if source.startswith("Livres"): df=scraper_livres(int(pages))
                elif source.startswith("Voitures"): df=scraper_gaaraas(int(pages))
                else: df=scraper_motos(int(pages))
            if df.empty: st.warning("Aucune donnée récupérée. Le site est peut-être indisponible ou sa structure HTML a changé.")
            else:
                enregistrer_table(df,SOURCES[source]["table"])
                st.success(f"Collecte terminée : {len(df):,} lignes enregistrées.")
                st.dataframe(df,use_container_width=True)
                st.download_button("Télécharger le résultat (CSV)",df.to_csv(index=False).encode("utf-8-sig"),file_name="collecte_"+SOURCES[source]["table"]+".csv",mime="text/csv")
        except Exception as exc: st.error(str(exc))
    st.info("Les bulletins ANACIM sont des documents PDF et ne sont pas des pages web à scraper. Ils sont consultables dans le menu « Bulletins météo ANACIM ».")

# ------------------------------ Données brutes -------------------------------
elif menu=="Télécharger les données brutes":
    st.markdown("<div class='section-title'>Téléchargement des données brutes</div>",unsafe_allow_html=True)
    st.write("Télécharge les exports originaux des collectes ainsi que les bulletins climatologiques ANACIM.")
    for source in list(SOURCES)[:3]:
        df,p=lire_donnees_brutes(source)
        with st.container(border=True):
            gauche,droite=st.columns([3,1])
            gauche.markdown(f"**{SOURCES[source]['icon']} {source}**")
            gauche.caption(f"{len(df):,} lignes · {len(df.columns)} colonnes" if not df.empty else "Fichier Excel brut non trouvé.")
            if p:
                droite.download_button("Télécharger Excel",p.read_bytes(),file_name=p.name,mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",key="xlsx_"+source)
                st.download_button("Télécharger CSV",df.to_csv(index=False).encode("utf-8-sig"),file_name=p.stem.strip()+".csv",mime="text/csv",key="csv_"+source)
    pdfs=lister_bulletins()
    st.markdown("#### 🌦️ Bulletins climatologiques ANACIM")
    if pdfs:
        st.success(f"{len(pdfs)} bulletins PDF disponibles.")
        mem=io.BytesIO()
        with zipfile.ZipFile(mem,"w",zipfile.ZIP_DEFLATED) as zf:
            for pdf in pdfs: zf.write(pdf,pdf.relative_to(PDF_DIR))
        st.download_button("Télécharger les 11 bulletins (ZIP)",mem.getvalue(),file_name="Bulletins_ANACIM.zip",mime="application/zip",use_container_width=True)
        for pdf in pdfs:
            rel=pdf.relative_to(PDF_DIR).as_posix()
            st.download_button(f"📄 Télécharger {rel}",pdf.read_bytes(),file_name=pdf.name,mime="application/pdf",key="pdf_"+str(pdf))
    else: st.error("Aucun PDF ANACIM trouvé dans le dossier data/bulletins_anacim.")

# ------------------------------ Dashboard -----------------------------------
elif menu=="Tableau de bord des données nettoyées":
    st.markdown("<div class='section-title'>Tableau de bord des données nettoyées</div>",unsafe_allow_html=True)
    source=st.selectbox("Choisir une source de données",list(SOURCES.keys()),format_func=lambda x:f"{SOURCES[x]['icon']}  {x}")
    df=lire_donnees_nettoyees(source)
    if df.empty:
        st.warning("Aucune donnée disponible pour cette source. Vérifie la base Projet.db ou le fichier CSV associé.")
    else:
        filtre=next((c for c in ["region","localisation","categorie","station","marque"] if c in df.columns and df[c].nunique(dropna=True)>1),None)
        filtre_df=df.copy()
        if filtre:
            options=sorted(filtre_df[filtre].dropna().astype(str).unique())
            choix=st.multiselect(f"Filtrer par {filtre}",options)
            if choix: filtre_df=filtre_df[filtre_df[filtre].astype(str).isin(choix)]
        c1,c2,c3=st.columns(3)
        c1.metric("Observations",f"{len(filtre_df):,}")
        c2.metric("Variables",len(filtre_df.columns))
        c3.metric("Valeurs manquantes",f"{int(filtre_df.isna().sum().sum()):,}")
        st.markdown("#### Aperçu des données")
        st.dataframe(filtre_df,use_container_width=True,height=350)
        st.download_button("Exporter les données filtrées (CSV)",filtre_df.to_csv(index=False).encode("utf-8-sig"),file_name="donnees_nettoyees.csv",mime="text/csv")
        st.markdown("#### Visualisations")
        if source.startswith("Livres"):
            g1,g2=st.columns(2)
            if "note" in filtre_df: g1.bar_chart(filtre_df["note"].astype(str).value_counts())
            if "categorie" in filtre_df: g2.bar_chart(filtre_df["categorie"].value_counts().head(12))
        elif source.startswith("Voitures"):
            g1,g2=st.columns(2)
            if "marque" in filtre_df: g1.bar_chart(filtre_df["marque"].value_counts().head(12))
            if "annee" in filtre_df:
                g2.bar_chart(filtre_df["annee"].astype(str).value_counts().sort_index())
        elif source.startswith("Motos"):
            g1,g2=st.columns(2)
            if "localisation" in filtre_df: g1.bar_chart(filtre_df["localisation"].value_counts().head(12))
            if "type" in filtre_df: g2.bar_chart(filtre_df["type"].value_counts().head(12))
        else:
            cols=[c for c in ["tmax_maxmax","tmax_minmax","tmin_maxmin","tmin_minmin"] if c in filtre_df.columns]
            if cols and {"annee","mois"}.issubset(filtre_df.columns):
                temp=filtre_df.copy()
                temp["Période"]=temp["annee"].astype(str)+"-"+temp["mois"].astype(str).str.zfill(2)
                st.line_chart(temp.groupby("Période")[cols].mean().sort_index())
            if "station" in filtre_df and "tmax_maxmax" in filtre_df:
                st.bar_chart(filtre_df.groupby("station")["tmax_maxmax"].mean().sort_values(ascending=False).head(15))

# ------------------------------ Visualisation PDF ---------------------------
elif menu=="Bulletins météo ANACIM":
    st.markdown("<div class='section-title'>Bulletins climatologiques de l'ANACIM</div>",unsafe_allow_html=True)
    st.write("Les bulletins PDF transmis avec le projet sont intégrés à l'application. Tu peux les consulter et les télécharger individuellement.")
    pdfs=lister_bulletins()
    if not pdfs:
        st.error("Les bulletins sont absents. Vérifie le dossier data/bulletins_anacim.")
    else:
        annees=sorted({p.parent.name.replace("Bulletins_","") for p in pdfs})
        annee=st.selectbox("Choisir l'année",annees)
        disponibles=[p for p in pdfs if p.parent.name.endswith(annee)]
        noms={p.stem.replace("climato_","").replace("_"," ").title():p for p in disponibles}
        mois=st.selectbox("Choisir le mois",list(noms))
        pdf=noms[mois]
        st.success(f"Bulletin disponible : {mois} {annee}")
        st.download_button("⬇ Télécharger le bulletin PDF",pdf.read_bytes(),file_name=pdf.name,mime="application/pdf",use_container_width=True)
        b64=base64.b64encode(pdf.read_bytes()).decode("ascii")
        components.html(f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="760" style="border:0;border-radius:12px;"></iframe>',height=780,scrolling=True)
        st.markdown("---")
        if st.button("Extraire les observations météo des PDF",use_container_width=True):
            try:
                with st.spinner("Lecture des tableaux contenus dans les bulletins…"):
                    meteo=extraire_donnees_meteo()
                if meteo.empty: st.warning("Aucune ligne n'a pu être extraite automatiquement. Les PDF restent consultables et téléchargeables ci-dessus.")
                else:
                    enregistrer_table(meteo,"Meteo_table")
                    meteo.to_csv(DATA_DIR/"meteo_nettoyees.csv",index=False)
                    st.success(f"{len(meteo):,} observations météo extraites et enregistrées.")
                    st.dataframe(meteo,use_container_width=True)
            except Exception as exc: st.error(f"Extraction impossible : {exc}")

# ------------------------------ Formulaires ---------------------------------
else:
    st.markdown("<div class='section-title'>Évaluer l'application</div>",unsafe_allow_html=True)
    st.write("Choisis un formulaire pour donner ton avis sur l'application.")
    a,b=st.columns(2)
    with a:
        st.markdown("<div class='info-card'><h3>📝 KoboToolbox</h3><p class='small-muted'>Formulaire d'évaluation</p></div>",unsafe_allow_html=True)
        st.link_button("Ouvrir le formulaire Kobo ↗",KOBO_URL,use_container_width=True)
    with b:
        st.markdown("<div class='info-card'><h3>📋 Google Forms</h3><p class='small-muted'>Formulaire d'évaluation</p></div>",unsafe_allow_html=True)
        st.link_button("Ouvrir Google Forms ↗",GOOGLE_FORM_URL,use_container_width=True)
    st.info("Pour revenir automatiquement après l'envoi, configure l'URL publique de l'application dans les paramètres de confirmation du formulaire (lorsque le fournisseur le permet).")
    if APP_URL:
        st.link_button("↩ Revenir à MY DATA APP",APP_URL,use_container_width=True)

st.markdown("<div style='text-align:center;color:#78909a;font-size:.8rem;padding:28px 0 12px'>MY DATA APP · Projet de collecte et d'analyse de données · Sénégal</div>",unsafe_allow_html=True)
