from pathlib import Path
import io, re, sqlite3, zipfile, time
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "Projet.db"
KOBO_URL = "https://ee.kobotoolbox.org/x/qWuVShhT"
GOOGLE_FORM_URL = "https://forms.gle/RKzXju7GWWJKN6FVA"
APP_URL = ""  # Facultatif : coller ici l'URL publique Streamlit pour les liens de retour des formulaires.

st.set_page_config(page_title="MY DATA APP | Data Explorer", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

# ----------------------------- Style ---------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
html, body, [class*="css"] {font-family:'DM Sans',sans-serif;}
.stApp {background:linear-gradient(135deg,#f4f8fb 0%,#edf4f5 100%); color:#17313b;}
[data-testid="stSidebar"] {background:#173944;}
[data-testid="stSidebar"] * {color:#f4fbfc !important;}
.hero {padding:30px 34px;border-radius:22px;background:linear-gradient(115deg,#123642,#176477);color:white;margin-bottom:22px;box-shadow:0 12px 28px #17394420;}
.hero h1 {font-family:Manrope,sans-serif;font-size:2.35rem;font-weight:800;margin:0;color:white;letter-spacing:-1px;}
.hero p {font-size:1.02rem;color:#d6edf0;margin:8px 0 0 0;}
.eyebrow {font-size:.75rem;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:#9dd8dc;margin-bottom:8px;}
.section-title {font-family:Manrope,sans-serif;font-weight:800;color:#173944;font-size:1.45rem;margin:18px 0 8px;}
.metric-card {background:white;border:1px solid #e0eaed;border-radius:16px;padding:18px 20px;box-shadow:0 5px 16px #163b4510;}
.metric-label {font-size:.83rem;color:#607780;font-weight:600;}
.metric-value {font-family:Manrope,sans-serif;font-size:1.75rem;font-weight:800;color:#176477;}
.info-card {background:white;border:1px solid #e0eaed;border-radius:16px;padding:18px 20px;margin:8px 0;}
.small-muted {color:#69808a;font-size:.88rem;}
.stButton>button,.stDownloadButton>button {border-radius:11px;border:0;background:#176477;color:white;font-weight:700;min-height:2.7rem;}
.stButton>button:hover,.stDownloadButton>button:hover {background:#124b5a;color:white;border:0;}
[data-testid="stDataFrame"] {border:1px solid #dce8eb;border-radius:12px;overflow:hidden;}
</style>
""", unsafe_allow_html=True)

# ----------------------------- Données -------------------------------------
SOURCES = {
    "Livres — Books to Scrape": {"table":"Books_table", "clean":"books_nettoyees.csv", "raw_candidates":["books_toscrape .xlsx","books_toscrape.xlsx"], "icon":"📚"},
    "Voitures — Gaaraas": {"table":"Gaaraas_table", "clean":"gaaraas_nettoyees.csv", "raw_candidates":["gaaraas .xlsx","gaaraas.xlsx"], "icon":"🚗"},
    "Motos — Dakar-Auto": {"table":"Motos_table", "clean":"motos_nettoyees.csv", "raw_candidates":["dakar_auto_motos.xlsx"], "icon":"🏍️"},
    "Météo — Bulletins ANACIM": {"table":"Meteo_table", "clean":"meteo_nettoyees.csv", "raw_candidates":[], "icon":"🌦️"},
}

def find_raw(candidates):
    for name in candidates:
        path = DATA_DIR / name
        if path.exists(): return path
    # Tolère les différences d'espaces et de casse
    wanted = {re.sub(r"\s+", "", x).lower() for x in candidates}
    for path in DATA_DIR.glob("*.xlsx"):
        if re.sub(r"\s+", "", path.name).lower() in wanted: return path
    return None

def read_clean(source_name):
    info = SOURCES[source_name]
    # La base fournie dans le projet contient déjà les quatre tables nettoyées.
    if DB_PATH.exists():
        try:
            with sqlite3.connect(DB_PATH) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if info["table"] in tables:
                    return pd.read_sql_query(f'SELECT * FROM "{info["table"]}"', conn)
        except Exception as exc:
            st.warning(f"Lecture SQLite impossible : {exc}")
    csv_path = DATA_DIR / info["clean"]
    if csv_path.exists(): return pd.read_csv(csv_path)
    return pd.DataFrame()

def read_raw(source_name):
    path = find_raw(SOURCES[source_name]["raw_candidates"])
    if path and path.exists(): return pd.read_excel(path), path
    return pd.DataFrame(), None

def save_to_db(df, table):
    DATA_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql(table, conn, if_exists="replace", index=False)

# ----------------------------- Scraping Selenium ---------------------------
def make_driver():
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,1000")
        return webdriver.Chrome(options=options)
    except Exception as exc:
        raise RuntimeError("Selenium/Chrome n'est pas disponible. Vérifie l'installation de Chrome et de selenium. Détail : " + str(exc))

def scrape_books_selenium(nb_pages):
    from selenium.webdriver.common.by import By
    driver = make_driver(); rows=[]
    try:
        for page in range(1, nb_pages+1):
            driver.get(f"https://books.toscrape.com/catalogue/page-{page}.html")
            time.sleep(.4)
            cards = driver.find_elements(By.CSS_SELECTOR, "article.product_pod")
            for card in cards:
                try:
                    title = card.find_element(By.CSS_SELECTOR,"h3 a").get_attribute("title")
                    price = card.find_element(By.CSS_SELECTOR,".price_color").text
                    availability = card.find_element(By.CSS_SELECTOR,".availability").text.strip()
                    rating = card.find_element(By.CSS_SELECTOR,"p.star-rating").get_attribute("class").split()[-1]
                    rows.append({"titre":title,"prix":price,"disponibilite":availability,"note":rating,"page":page})
                except Exception: continue
    finally: driver.quit()
    return pd.DataFrame(rows)

def scrape_gaaraas_selenium(nb_pages):
    from selenium.webdriver.common.by import By
    driver = make_driver(); rows=[]
    try:
        for page in range(1, nb_pages+1):
            driver.get(f"https://www.gaaraas.com/fr/users/dakar-auto?page={page}")
            time.sleep(1)
            cards = driver.find_elements(By.CSS_SELECTOR,"a.common-ad-card")
            for card in cards:
                try:
                    title = card.find_element(By.CSS_SELECTOR,"h4").text.strip()
                    parts=title.split()
                    rows.append({"marque":parts[1] if len(parts)>1 else "", "modele":" ".join(parts[2:]), "annee":parts[0] if parts else "", "prix":card.find_element(By.CSS_SELECTOR,"span.price-wrap").text, "kilometrage":card.find_element(By.CSS_SELECTOR,"div.ad-vehicle-mileage").text, "boite_vitesses":card.find_element(By.CSS_SELECTOR,"div.transmission").text, "region":card.find_element(By.CSS_SELECTOR,"div.location").text})
                except Exception: continue
    finally: driver.quit()
    return pd.DataFrame(rows)

def extract_weather_pdfs():
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("Installe pdfplumber (pip install pdfplumber) pour lire les bulletins ANACIM.")
    month_map={"janvier":1,"fevrier":2,"février":2,"mars":3,"avril":4,"mai":5,"juin":6,"juillet":7,"aout":8,"août":8,"septembre":9,"octobre":10,"novembre":11,"decembre":12,"décembre":12}
    rows=[]; pdf_dir=DATA_DIR/"bulletins_anacim"
    for pdf in sorted(pdf_dir.glob("Bulletins_20*/*.pdf")):
        year_match=re.search(r"Bulletins_(\d{4})",str(pdf))
        month_match=re.search(r"climato_(.+?)\.pdf$",pdf.name,re.I)
        if not year_match or not month_match: continue
        month=month_map.get(month_match.group(1).lower())
        if not month: continue
        with pdfplumber.open(pdf) as doc:
            if len(doc.pages)<8: continue
            tables=doc.pages[7].extract_tables()
        if not tables or not tables[0]: continue
        table=tables[0]
        # Les bulletins fournis suivent la structure de l'extraction du notebook : ligne 3 = entêtes.
        headers=[str(x).strip().lower().replace(" ","_") if x else "" for x in table[1]]
        for raw in table[2:]:
            if not raw or not raw[0]: continue
            vals=dict(zip(headers,raw))
            vals={str(k).strip():v for k,v in vals.items()}
            station=str(raw[0]).strip()
            if not station or station.lower() in {"station","stations"}: continue
            def number(value):
                try: return float(str(value).replace(" ","").replace(",","."))
                except: return None
            # Utilise les positions de colonnes décrites dans le notebook du projet.
            nums=[number(v) for v in raw[1:5]]
            if len(nums)<4: continue
            rows.append({"station":station,"tmax_maxmax":nums[0],"tmax_minmax":nums[1],"tmin_maxmin":nums[2],"tmin_minmin":nums[3],"annee":int(year_match.group(1)),"mois":month})
    df=pd.DataFrame(rows)
    if not df.empty:
        for col in ["tmax_maxmax","tmax_minmax","tmin_maxmin","tmin_minmin"]:
            df[col]=pd.to_numeric(df[col],errors="coerce")
        df=df.dropna(subset=["station"]).drop_duplicates().reset_index(drop=True)
    return df

# ----------------------------- En-tête -------------------------------------
st.markdown("<div class='hero'><div class='eyebrow'>Plateforme de collecte & analyse</div><h1>MY DATA APP</h1><p>Collecter · Télécharger · Explorer · Comprendre les données</p></div>",unsafe_allow_html=True)
with st.sidebar:
    st.markdown("### MY DATA APP")
    st.caption("Espace de navigation")
    menu=st.radio("Menu",["Accueil","Scraper des données","Télécharger les données brutes","Dashboard des données nettoyées","Évaluer l'application"],label_visibility="collapsed")
    st.markdown("---")
    st.caption("Projet Data Collection · Sénégal")

if menu=="Accueil":
    st.markdown("<div class='section-title'>Bienvenue sur votre espace Data</div>",unsafe_allow_html=True)
    st.write("Cette application rassemble les données collectées sur quatre ressources : livres, annonces automobiles, motos et bulletins climatologiques de l'ANACIM.")
    cols=st.columns(4)
    for col,(name,info) in zip(cols,SOURCES.items()):
        df=read_clean(name)
        with col:
            st.markdown(f"<div class='metric-card'><div class='metric-label'>{info['icon']} {name.split('—')[0].strip()}</div><div class='metric-value'>{len(df):,}</div><div class='small-muted'>lignes nettoyées disponibles</div></div>",unsafe_allow_html=True)
    st.markdown("<div class='section-title'>Parcours de l'application</div>",unsafe_allow_html=True)
    a,b,c=st.columns(3)
    a.info("**01 · Collecte**\n\nLancer le scraping Selenium pour les livres et les annonces Gaaraas, ou recharger les collectes locales motos et météo.")
    b.info("**02 · Téléchargement**\n\nRécupérer les fichiers bruts issus de Web Scraper et les bulletins PDF ANACIM.")
    c.info("**03 · Analyse**\n\nExplorer les tables SQL, filtrer les données et consulter les graphiques descriptifs.")

elif menu=="Scraper des données":
    st.markdown("<div class='section-title'>Collecte des données</div>",unsafe_allow_html=True)
    st.write("Choisis une ressource. Les livres et les annonces Gaaraas sont collectés en direct avec Selenium. Les motos sont chargées depuis la collecte Web Scraper fournie. Les données météo sont extraites des bulletins ANACIM fournis dans le projet.")
    source=st.selectbox("Ressource à collecter",list(SOURCES.keys()),format_func=lambda x:f"{SOURCES[x]['icon']}  {x}")
    if source.startswith("Livres") or source.startswith("Voitures"):
        pages=st.number_input("Nombre de pages à parcourir",min_value=1,max_value=100,value=3 if source.startswith("Livres") else 5,step=1)
        st.caption("Livres : jusqu'à 50 pages. Gaaraas : jusqu'à 100 pages.")
        if st.button("▶ Lancer la collecte Selenium",use_container_width=True):
            try:
                with st.spinner("Ouverture du navigateur et collecte des pages…"):
                    df=scrape_books_selenium(int(pages)) if source.startswith("Livres") else scrape_gaaraas_selenium(int(pages))
                if df.empty: st.warning("Aucune ligne n'a été récupérée. Le site a peut-être modifié sa structure.")
                else:
                    table=SOURCES[source]["table"]
                    save_to_db(df,table)
                    st.success(f"Collecte terminée : {len(df):,} lignes enregistrées dans {table}.")
                    st.dataframe(df.head(100),use_container_width=True)
                    st.download_button("Télécharger le résultat (CSV)",df.to_csv(index=False).encode("utf-8-sig"),file_name=f"{table.lower()}_collecte.csv",mime="text/csv")
            except Exception as exc: st.error(str(exc))
    elif source.startswith("Motos"):
        df=read_clean(source)
        raw,path=read_raw(source)
        if st.button("↻ Charger la collecte Dakar-Auto",use_container_width=True):
            if not df.empty:
                save_to_db(df,SOURCES[source]["table"]); st.success(f"{len(df):,} annonces motos chargées depuis le fichier nettoyé.")
            elif not raw.empty:
                save_to_db(raw,SOURCES[source]["table"]); st.success(f"{len(raw):,} lignes brutes chargées dans SQLite.")
            else: st.error("Fichier de collecte Dakar-Auto introuvable dans data/.")
        st.caption(f"Données nettoyées disponibles : {len(df):,} lignes · Données brutes : {len(raw):,} lignes.")
    else:
        if st.button("↻ Extraire les bulletins ANACIM",use_container_width=True):
            try:
                with st.spinner("Lecture des bulletins PDF…"):
                    df=extract_weather_pdfs()
                if df.empty: st.warning("Aucune table météo n'a été extraite. Vérifie la structure des pages 8 des PDF.")
                else:
                    save_to_db(df,SOURCES[source]["table"])
                    df.to_csv(DATA_DIR/"meteo_nettoyees.csv",index=False)
                    st.success(f"Extraction terminée : {len(df):,} observations météo enregistrées.")
                    st.dataframe(df,use_container_width=True)
            except Exception as exc: st.error(f"Extraction météo impossible : {exc}")

elif menu=="Télécharger les données brutes":
    st.markdown("<div class='section-title'>Téléchargement des données brutes</div>",unsafe_allow_html=True)
    st.write("Les fichiers ci-dessous sont les exports bruts de Web Scraper présents dans ton dossier de projet. Les bulletins ANACIM sont proposés séparément au format PDF.")
    for source in list(SOURCES)[:3]:
        raw,path=read_raw(source)
        with st.container(border=True):
            left,right=st.columns([3,1])
            left.markdown(f"**{SOURCES[source]['icon']} {source}**")
            left.caption(f"{len(raw):,} lignes · {len(raw.columns)} colonnes" if not raw.empty else "Fichier brut non disponible")
            if path:
                right.download_button("Télécharger Excel",path.read_bytes(),file_name=path.name,mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",key=f"raw_{source}")
                st.download_button("Télécharger CSV",raw.to_csv(index=False).encode("utf-8-sig"),file_name=path.stem.strip()+".csv",mime="text/csv",key=f"csv_{source}")
            else: right.warning("Fichier absent")
    pdf_dir=DATA_DIR/"bulletins_anacim"
    pdfs=list(pdf_dir.rglob("*.pdf")) if pdf_dir.exists() else []
    if pdfs:
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as zf:
            for pdf in pdfs: zf.write(pdf,pdf.relative_to(pdf_dir))
        st.markdown("#### 🌦️ Bulletins climatologiques ANACIM")
        st.caption(f"{len(pdfs)} bulletins PDF disponibles (2020–2021).")
        st.download_button("Télécharger tous les bulletins (ZIP)",buffer.getvalue(),file_name="bulletins_ANACIM_2020_2021.zip",mime="application/zip")
    else: st.warning("Aucun bulletin PDF trouvé dans data/bulletins_anacim.")

elif menu=="Dashboard des données nettoyées":
    st.markdown("<div class='section-title'>Tableau de bord des données nettoyées</div>",unsafe_allow_html=True)
    source=st.selectbox("Choisir une source",list(SOURCES.keys()),format_func=lambda x:f"{SOURCES[x]['icon']}  {x}")
    df=read_clean(source)
    if df.empty:
        st.warning("Aucune donnée nettoyée disponible pour cette source. Lance d'abord la collecte ou vérifie le fichier CSV/SQLite.")
    else:
        # Filtres légers et génériques
        filtered=df.copy()
        filter_col=next((c for c in ["region","localisation","categorie","station","marque"] if c in filtered.columns and filtered[c].nunique(dropna=True)>1),None)
        if filter_col:
            choices=sorted(filtered[filter_col].dropna().astype(str).unique().tolist())
            selected=st.multiselect(f"Filtrer par {filter_col}",choices,default=[])
            if selected: filtered=filtered[filtered[filter_col].astype(str).isin(selected)]
        c1,c2,c3=st.columns(3)
        c1.metric("Observations",f"{len(filtered):,}")
        c2.metric("Variables",len(filtered.columns))
        c3.metric("Valeurs manquantes",f"{int(filtered.isna().sum().sum()):,}")
        st.markdown("#### Aperçu des données")
        st.dataframe(filtered,use_container_width=True,height=340)
        st.download_button("Exporter les données filtrées (CSV)",filtered.to_csv(index=False).encode("utf-8-sig"),file_name="donnees_nettoyees.csv",mime="text/csv")
        st.markdown("#### Visualisations")
        if source.startswith("Livres"):
            x,y=st.columns(2)
            if "note" in filtered: x.bar_chart(filtered["note"].astype(str).value_counts().sort_index(),height=300)
            if "categorie" in filtered: y.bar_chart(filtered["categorie"].value_counts().head(12),height=300)
            if "prix" in filtered:
                vals=pd.to_numeric(filtered["prix"].astype(str).str.replace(r"[^0-9.,]","",regex=True).str.replace(",","."),errors="coerce")
                st.metric("Prix moyen",f"{vals.mean():.2f} (unité du site)" if vals.notna().any() else "Non disponible")
        elif source.startswith("Voitures"):
            x,y=st.columns(2)
            if "marque" in filtered: x.bar_chart(filtered["marque"].value_counts().head(12),height=300)
            if "annee" in filtered and "prix" in filtered:
                tmp=filtered.assign(annee_num=pd.to_numeric(filtered.annee,errors="coerce"),prix_num=pd.to_numeric(filtered.prix.astype(str).str.replace(r"[^0-9]","",regex=True),errors="coerce"))
                y.line_chart(tmp.groupby("annee_num")["prix_num"].mean().dropna().sort_index(),height=300)
        elif source.startswith("Motos"):
            x,y=st.columns(2)
            if "localisation" in filtered: x.bar_chart(filtered["localisation"].value_counts().head(12),height=300)
            if "prix" in filtered:
                p=pd.to_numeric(filtered["prix"].astype(str).str.replace(r"[^0-9]","",regex=True),errors="coerce")
                st.metric("Prix médian",f"{p.median():,.0f} FCFA" if p.notna().any() else "Non disponible")
            if "type" in filtered: y.bar_chart(filtered["type"].value_counts().head(10),height=300)
        else:
            numeric=[c for c in ["tmax_maxmax","tmax_minmax","tmin_maxmin","tmin_minmin"] if c in filtered.columns]
            if "annee" in filtered and "mois" in filtered and numeric:
                filtered["periode"]=filtered["annee"].astype(str)+"-"+filtered["mois"].astype(str).str.zfill(2)
                st.line_chart(filtered.groupby("periode")[numeric].mean().sort_index(),height=350)
            if "station" in filtered and "tmax_maxmax" in filtered:
                st.bar_chart(filtered.groupby("station")["tmax_maxmax"].mean().sort_values(ascending=False).head(15),height=350)

else:
    st.markdown("<div class='section-title'>Votre avis nous aide à améliorer l'application</div>",unsafe_allow_html=True)
    st.write("Deux formulaires d'évaluation sont disponibles. Ouvre le formulaire de ton choix dans un nouvel onglet. Après validation, utilise le lien de retour affiché dans le message de confirmation du formulaire (à configurer dans les paramètres de fin).")
    a,b=st.columns(2)
    with a:
        st.markdown("<div class='info-card'><h3>📝 KoboToolbox</h3><p class='small-muted'>Formulaire d'évaluation Kobo</p></div>",unsafe_allow_html=True)
        st.link_button("Ouvrir le formulaire Kobo ↗",KOBO_URL,use_container_width=True)
    with b:
        st.markdown("<div class='info-card'><h3>📋 Google Forms</h3><p class='small-muted'>Formulaire d'évaluation Google</p></div>",unsafe_allow_html=True)
        st.link_button("Ouvrir Google Forms ↗",GOOGLE_FORM_URL,use_container_width=True)
    st.markdown("---")
    if APP_URL:
        st.link_button("↩ Revenir à MY DATA APP",APP_URL,use_container_width=True)
    else:
        st.info("Pour permettre un retour direct après soumission, ajoute l'URL publique de l'application dans APP_URL en haut de ce fichier, puis configure cette même URL dans les paramètres de fin de Kobo et dans le message de confirmation Google Forms.")

st.markdown("<div style='text-align:center;color:#78909a;font-size:.8rem;padding:30px 0 10px'>MY DATA APP · Data Collection Project · Sources : Books to Scrape, Gaaraas, Dakar-Auto & ANACIM</div>",unsafe_allow_html=True)
