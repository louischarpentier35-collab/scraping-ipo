"""Dashboard Streamlit : sur quelle IPO miser ? (lancer avec : streamlit run app.py)"""
import altair as alt
import pandas as pd
import streamlit as st

import donnees as d

SEUIL = 20  # en dessous de 20 IPO, un groupe est trop petit pour conclure
BLEU, ROUGE, GRIS = "#2a78d6", "#e34948", "#c3c2b7"

MESURES = {
    "Rendement médian (%)": "median",
    "Part de gagnantes (%)": "gagnantes",
    "Part de coulées (%)": "coulees",
    "Score pondéré par l'ancienneté": "score",
    "Nombre d'IPO": "nb",
}
VARIABLES = {
    "Mois": "mois", "Année": "annee", "Secteur": "secteur", "Pays": "pays",
    "Âge à l'IPO": "tranche_age", "Prix d'introduction": "tranche_prix",
}
ORDRES = {"mois": d.MOIS, "tranche_age": d.TRANCHES_AGE, "tranche_prix": d.TRANCHES_PRIX}

st.set_page_config(page_title="Sur quelle IPO miser ?", layout="wide")


@st.cache_data
def charger_depuis_le_disque(liste, fiches):
    return d.preparer(liste, fiches)


def charger():
    fichiers = d.trouver_csv()
    if fichiers:
        return charger_depuis_le_disque(*fichiers)
    st.info("Les CSV ne sont pas dans le dossier : déposez la liste des IPO et les fiches.")
    deposes = st.file_uploader("Fichiers CSV", type="csv", accept_multiple_files=True)
    liste = [f for f in deposes if f.name == d.FICHIER_LISTE]
    fiches = [f for f in deposes if f.name.endswith("_profiles.csv")]
    if not liste or not fiches:
        st.stop()
    return d.preparer(liste[0], fiches)


def presentation(sert, analyse_de, choix):
    """Le même encadré en tête de chaque onglet."""
    st.info(f"**À quoi sert cet onglet ?** {sert}\n\n"
            f"**Ce qu'il analyse :** {analyse_de}\n\n"
            f"**Ce que vous pouvez choisir :** {choix}")


def barres(res, colonne, mesure, titre, lecture, ordre=None):
    """Graphique en barres ; les groupes de moins de 20 IPO sont grisés."""
    res = res.copy()
    res["fiable"] = res["nb"] >= SEUIL
    horizontal = ordre is None  # secteurs et pays : noms longs, barres horizontales
    if ordre is None:
        ordre = res.sort_values(mesure, ascending=False)[colonne].tolist()
    petit = alt.when(~alt.datum.fiable).then(alt.value(GRIS))
    if mesure == "median":
        couleur = petit.when(alt.datum.median >= 0).then(alt.value(BLEU)).otherwise(alt.value(ROUGE))
    else:
        couleur = petit.otherwise(alt.value(ROUGE if mesure == "coulees" else BLEU))
    nom_axe = alt.Axis(labelOverlap=False, labelLimit=170, labelAngle=0 if horizontal else -35)
    categorie = alt.Y if horizontal else alt.X
    valeur = alt.X if horizontal else alt.Y
    position = {
        "y" if horizontal else "x": categorie(f"{colonne}:N", sort=ordre, title=None, axis=nom_axe),
        "x" if horizontal else "y": valeur(f"{mesure}:Q", title=None),
    }
    graphique = alt.Chart(res).mark_bar(cornerRadiusEnd=4).encode(
        color=couleur,
        tooltip=[alt.Tooltip(f"{colonne}:N", title="Groupe"), alt.Tooltip("nb:Q", title="Nombre d'IPO"),
                 alt.Tooltip(f"{mesure}:Q", title=titre, format=".2f")],
        **position,
    ).properties(title=titre, height=360)
    st.altair_chart(graphique, width="stretch")
    st.caption("**Comment lire :** " + lecture)


LIRE_MEDIAN = ("le gain ou la perte de l'IPO « du milieu ». -50 % veut dire que la moitié des IPO "
               "du groupe ont perdu plus de la moitié de leur valeur. Plus c'est haut, mieux c'est.")
LIRE_COULEES = ("sur 100 IPO du groupe, combien ont perdu au moins 80 % de leur valeur. "
                "Plus c'est bas, mieux c'est.")


def tableau(res, nom_colonne):
    with st.expander("Voir le tableau de chiffres"):
        st.dataframe(
        res.rename(columns={
            res.columns[0]: nom_colonne, "nb": "Nombre d'IPO", "score": "Score",
            "median": "Rendement médian (%)", "gagnantes": "Gagnantes (%)",
            "coulees": "Coulées (%)",
        }).round(2),
        hide_index=True, width="stretch",
    )


def phrase_extremes(res, colonne):
    """Meilleur et pire groupe (rendement médian), parmi les groupes assez grands."""
    fiables = res[res["nb"] >= SEUIL]
    if len(fiables) < 2:
        st.warning("Pas assez d'IPO avec ces filtres pour comparer.")
        return
    haut = fiables.loc[fiables["median"].idxmax()]
    bas = fiables.loc[fiables["median"].idxmin()]
    a, b = st.columns(2)
    a.metric("Celui qui s'en sort le mieux", str(haut[colonne]))
    a.caption(f"rendement médian {haut['median']:+.0f} % · {haut['nb']} IPO")
    b.metric("Celui qui s'en sort le moins bien", str(bas[colonne]))
    b.caption(f"rendement médian {bas['median']:+.0f} % · {bas['nb']} IPO")


def analyse(t, colonne, nom, ordre=None):
    """Le bloc commun aux onglets : résumé, graphiques et tableau."""
    res = d.resumer(t, colonne)
    if res.empty:
        st.warning("Aucune IPO avec ces filtres.")
        return
    if ordre:
        res = res.set_index(colonne).reindex([v for v in ordre if v in set(res[colonne])]).reset_index()
    phrase_extremes(res, colonne)
    a, b = st.columns(2)
    with a:
        barres(res, colonne, "median", "Rendement médian (%)", LIRE_MEDIAN, ordre)
    with b:
        barres(res, colonne, "coulees", "Sociétés coulées (%)", LIRE_COULEES, ordre)
    st.caption(f"Une barre grise = moins de {SEUIL} IPO dans le groupe : trop peu pour conclure.")
    tableau(res, nom)


tout = charger()

st.title("Sur quelle IPO miser ?")
st.markdown("""
Une **IPO** (introduction en bourse) est le premier jour où une société vend ses actions au public.
Nous avons relevé les IPO américaines de 2019 à 2026 sur stockanalysis.com et regardé ce qu'elles sont devenues :
**à quel moment, dans quel secteur et avec quel profil valait-il mieux acheter ?**

Choisissez un onglet ci-dessous selon votre question. Les réglages de gauche changent les chiffres.
""")
with st.expander("Les mots à connaître (à lire en premier)"):
    st.markdown(f"""
- **Rendement** : ce que l'action a gagné ou perdu depuis son prix de départ. Acheté 10 $, vaut 5 $ : -50 %.
- **Médian** : la valeur du milieu. La moitié des IPO fait mieux, l'autre moitié fait moins bien.
- **Gagnante** : rendement positif. **Coulée** : a perdu au moins 80 %.
- **Score** (entre 0 et 1) : la part de gagnantes, où les IPO anciennes comptent plus que les récentes,
  car on a plus de recul sur elles. 0,30 ressemble à « environ 30 % de gagnantes ». Plus c'est haut, mieux c'est.
- **SPAC** : une société « coquille vide », cotée uniquement pour racheter plus tard une autre société.
  Ce n'est pas une vraie entreprise, on les retire donc par défaut.
- **Fiche** : la page de la société sur le site (secteur, pays, année de création).
- **Gris** (barre ou case) : moins de {SEUIL} IPO, trop peu pour conclure.
""")

# ---- Filtres de gauche (pour les onglets d'analyse) ----
st.sidebar.header("Réglages")
st.sidebar.caption("Ils changent les chiffres de tous les onglets, sauf « Chercher une IPO » "
                   "(qui a ses propres filtres).")
annees = st.sidebar.slider("Années des IPO", 2019, 2026, (2019, 2026),
                           help="Ne garder que les sociétés entrées en bourse pendant ces années.")
avec_spac = st.sidebar.checkbox("Inclure les SPAC", value=False,
                                help="Les SPAC sont des coquilles vides, sans activité. "
                                     "Décoché : on ne regarde que les vraies entreprises.")
fiche_seule = st.sidebar.checkbox("Seulement les sociétés avec fiche", value=False,
                                  help="Sert à vérifier qu'un résultat tient quand on ne garde "
                                       "que les sociétés dont on a la fiche détaillée.")

t = tout[tout["annee"].between(*annees)]
if not avec_spac:
    t = t[~t["spac"]]
if fiche_seule:
    t = t[t["a_une_fiche"]]
st.sidebar.metric("IPO analysées", int(t["rendement"].notna().sum()),
                  help="Nombre d'IPO prises en compte avec vos réglages (rendement connu).")

onglets = st.tabs(["Quand ?", "Quel secteur ?", "Quel profil ?", "Croiser deux critères",
                   "Chercher une IPO", "Méthode et limites"])

with onglets[0]:
    presentation("savoir s'il y a un mois plus favorable pour acheter une action à son entrée en bourse.",
                 "les IPO regroupées selon leur mois d'introduction, toutes années choisies confondues.",
                 "les années et les SPAC, dans les réglages à gauche.")
    res = d.resumer(t, "mois")
    if res.empty:
        st.warning("Aucune IPO avec ces filtres.")
    else:
        res = res.set_index("mois").reindex([m for m in d.MOIS if m in set(res["mois"])]).reset_index()
        fiables = res[res["nb"] >= SEUIL]  # on ne désigne pas un mois sur 3 ou 4 IPO
        haut = None
        if len(fiables) < 2:
            st.warning(f"Moins de deux mois comptent {SEUIL} IPO : on ne désigne pas de gagnant.")
        else:
            haut = fiables.loc[fiables["score"].idxmax()]
            bas = fiables.loc[fiables["score"].idxmin()]
            risque = fiables.loc[fiables["coulees"].idxmax()]
            a, b, c = st.columns(3)
            a.metric("Meilleur mois (score)", haut["mois"])
            a.caption(f"score {haut['score']:.2f} · {haut['nb']} IPO")
            b.metric("Moins bon mois (score)", bas["mois"])
            b.caption(f"score {bas['score']:.2f} · {bas['nb']} IPO")
            c.metric("Mois le plus risqué", risque["mois"])
            c.caption(f"{risque['coulees']:.0f} % de coulées · {risque['nb']} IPO")
            st.caption("Attention : les premiers mois du classement sont souvent très proches. "
                       "Changez les réglages : un bon résultat doit tenir.")

        st.subheader("Quel mois a le meilleur score ?")
        barres(res, "mois", "score", "Score du mois",
               "plus la barre est haute, plus les IPO de ce mois ont souvent fini en gain "
               "(les années anciennes comptent plus). 0,30 ≈ 30 % de gagnantes.", d.MOIS)
        st.subheader("Et combien gagne-t-on ou perd-on ?")
        a, b = st.columns(2)
        with a:
            barres(res, "mois", "median", "Rendement médian (%)", LIRE_MEDIAN, d.MOIS)
        with b:
            barres(res, "mois", "coulees", "Sociétés coulées (%)", LIRE_COULEES, d.MOIS)

        st.subheader("Le résultat se répète-t-il d'une année à l'autre ?")
        reg = res.merge(d.regularite(t), on="mois")
        if haut is not None:
            ligne = reg[reg["mois"] == haut["mois"]].iloc[0]
            st.markdown(f"Le meilleur mois (**{haut['mois']}**) a fait mieux qu'un mois ordinaire "
                        f"**{int(ligne['annees_au_dessus'])} année(s) sur {int(ligne['annees_observees'])}**. "
                        "Plus c'est proche du total, plus le résultat est régulier (et pas dû à la chance "
                        "d'une seule année).")
        with st.expander("Voir le tableau de chiffres pour chaque mois"):
            st.caption("« Années au-dessus » : nombre d'années où le mois fait mieux que "
                       "la médiane de toutes les IPO de la même année.")
            st.dataframe(
                reg.rename(columns={
                    "mois": "Mois", "nb": "Nombre d'IPO", "score": "Score",
                    "median": "Rendement médian (%)", "gagnantes": "Gagnantes (%)",
                    "coulees": "Coulées (%)", "annees_au_dessus": "Années au-dessus",
                    "annees_observees": "Années observées",
                }).round(2),
                hide_index=True, width="stretch",
            )

with onglets[1]:
    presentation("savoir dans quel domaine d'activité les IPO s'en sortent le mieux.",
                 "les IPO regroupées par secteur (santé, finance, technologie...). Les noms sont ceux du site, en anglais.",
                 "les années et les SPAC, dans les réglages à gauche.")
    st.caption(f"Seules les sociétés avec une fiche ont un secteur : "
               f"{int(t['secteur'].notna().sum())} IPO sur {len(t)}.")
    analyse(t, "secteur", "Secteur")

with onglets[2]:
    presentation("savoir quel type de société choisir.",
                 "les IPO regroupées selon une caractéristique de la société.",
                 "le critère ci-dessous : **pays** (les 8 plus fréquents), **âge à l'IPO** (années entre "
                 "la création et l'entrée en bourse), **prix d'introduction** (prix de départ d'une action) "
                 "ou **SPAC ou non**.")
    choix = st.radio("Comparer selon", ["Pays", "Âge à l'IPO", "Prix d'introduction", "SPAC ou non"],
                     horizontal=True)
    if choix == "SPAC ou non":
        st.caption("Ici les SPAC sont toujours incluses, quel que soit le filtre de gauche.")
        base = tout[tout["annee"].between(*annees)]
        if fiche_seule:
            base = base[base["a_une_fiche"]]
        base = base.assign(type=base["spac"].map({True: "SPAC", False: "Entreprise classique"}))
        analyse(base, "type", "Type")
    elif choix == "Pays":
        # on garde les 8 pays les plus fréquents, le reste devient "Autres pays"
        principaux = t["pays"].value_counts().head(8).index
        base = t.assign(pays=t["pays"].where(t["pays"].isin(principaux) | t["pays"].isna(), "Autres pays"))
        analyse(base, "pays", "Pays")
    else:
        colonne = VARIABLES[choix]
        analyse(t, colonne, choix, ORDRES[colonne])

with onglets[3]:
    presentation("regarder deux critères en même temps. Exemple : dans un secteur, "
                 "vaut-il mieux une action chère ou pas chère au départ ?",
                 "un tableau en couleurs : chaque case est le groupe d'IPO qui réunit les deux critères.",
                 "le critère en colonnes, le critère en lignes (mois, année, secteur, pays, âge, prix) "
                 "et ce que la couleur mesure.")
    a, b, c = st.columns(3)
    nom_x = a.selectbox("En colonnes", list(VARIABLES), index=5)
    nom_y = b.selectbox("En lignes", list(VARIABLES), index=2)
    nom_mesure = c.selectbox("Mesure", list(MESURES))
    x, y, mesure = VARIABLES[nom_x], VARIABLES[nom_y], MESURES[nom_mesure]
    if x == y:
        st.warning("Choisissez deux variables différentes.")
    else:
        base = t.dropna(subset=[x, y])
        if "pays" in (x, y):
            principaux = base["pays"].value_counts().head(8).index
            base = base.assign(pays=base["pays"].where(base["pays"].isin(principaux), "Autres pays"))
        cases = d.resumer(base.assign(case=list(zip(base[x], base[y]))), "case")
        if cases.empty:
            st.warning("Aucune IPO avec ces filtres.")
        else:
            cases[x] = cases["case"].str[0]
            cases[y] = cases["case"].str[1]
            cases = cases.drop(columns="case")
            if mesure != "nb":
                cases["valeur"] = cases[mesure].where(cases["nb"] >= SEUIL)
            else:
                cases["valeur"] = cases["nb"]
            if mesure == "median":
                echelle = alt.Scale(domain=[-80, 0, 80], range=[ROUGE, "#f0efec", BLEU], clamp=True, interpolate="rgb")
            else:
                echelle = alt.Scale(range=["#cde2fb", "#0d366b"])
            axe_x = alt.X(f"{x}:O", sort=ORDRES.get(x, "ascending"), title=nom_x)
            axe_y = alt.Y(f"{y}:O", sort=ORDRES.get(y, "ascending"), title=nom_y)
            infos = [x, y, "nb", alt.Tooltip(f"{mesure}:Q", format=".2f")]
            fond = alt.Chart(cases).mark_rect(color="#e8e7e3", stroke="white", strokeWidth=2).encode(
                x=axe_x, y=axe_y, tooltip=infos)
            couleurs = alt.Chart(cases.dropna(subset=["valeur"])).mark_rect(
                stroke="white", strokeWidth=2).encode(
                x=axe_x, y=axe_y, color=alt.Color("valeur:Q", scale=echelle, title=nom_mesure),
                tooltip=infos)
            st.altair_chart((fond + couleurs).properties(height=460), width="stretch")
            if mesure == "median":
                sens = "bleu = gain, rouge = perte, plus la couleur est foncée plus c'est marqué."
            else:
                sens = "plus la case est foncée, plus la valeur est grande."
                if mesure == "coulees":
                    sens += " Ici, foncé = beaucoup de sociétés coulées : à éviter."
            st.caption(f"**Comment lire :** {sens} Passez la souris sur une case pour voir le détail.")
            if mesure != "nb":
                st.caption(f"Cases grises : moins de {SEUIL} IPO, trop peu pour conclure.")
            with st.expander("Voir les chiffres"):
                st.dataframe(cases.drop(columns="valeur").round(2), hide_index=True, width="stretch")

with onglets[4]:
    presentation("retrouver une société précise ou afficher la liste des IPO.",
                 "rien n'est résumé ici : une ligne par société, avec son prix de départ, son prix "
                 "relevé et son rendement.",
                 "année, mois, secteur, pays, avec ou sans SPAC, ou une recherche par nom ou symbole "
                 "(le code de l'action, ex. ABNB). Cliquez sur un titre de colonne pour trier. "
                 "Les réglages de gauche ne s'appliquent pas ici.")
    a, b, c, e = st.columns(4)
    f_annees = a.multiselect("Année", sorted(tout["annee"].unique()), placeholder="Toutes")
    f_mois = b.multiselect("Mois", d.MOIS, placeholder="Tous")
    f_secteurs = c.multiselect("Secteur", sorted(tout["secteur"].dropna().unique()), placeholder="Tous")
    f_pays = e.multiselect("Pays", sorted(tout["pays"].dropna().unique()), placeholder="Tous")
    a, b = st.columns([1, 3])
    f_type = a.selectbox("Type", ["Toutes", "Sans les SPAC", "SPAC seulement"])
    recherche = b.text_input("Rechercher un nom ou un symbole")

    vue = tout
    for colonne, choisis in [("annee", f_annees), ("mois", f_mois),
                             ("secteur", f_secteurs), ("pays", f_pays)]:
        if choisis:
            vue = vue[vue[colonne].isin(choisis)]
    if f_type == "Sans les SPAC":
        vue = vue[~vue["spac"]]
    elif f_type == "SPAC seulement":
        vue = vue[vue["spac"]]
    if recherche:
        vue = vue[vue["nom"].str.contains(recherche, case=False, regex=False)
                  | vue["symbole"].str.contains(recherche, case=False, regex=False, na=False)]

    a, b, c = st.columns(3)
    a.metric("IPO affichées", len(vue))
    b.metric("Rendement médian", "—" if vue["rendement"].dropna().empty
             else f"{vue['rendement'].median():+.1f} %")
    c.metric("Avec une fiche", int(vue["a_une_fiche"].sum()))
    st.dataframe(
        vue[["date_ipo", "symbole", "nom", "prix_ipo", "prix_actuel", "rendement",
             "secteur", "industrie", "pays", "age", "spac"]],
        hide_index=True, width="stretch",
        column_config={
            "date_ipo": st.column_config.DateColumn("Date d'IPO", format="DD/MM/YYYY"),
            "symbole": "Symbole", "nom": "Société",
            "prix_ipo": st.column_config.NumberColumn("Prix d'IPO ($)", format="%.2f"),
            "prix_actuel": st.column_config.NumberColumn("Prix actuel ($)", format="%.2f"),
            "rendement": st.column_config.NumberColumn("Rendement (%)", format="%.1f"),
            "secteur": "Secteur", "industrie": "Industrie", "pays": "Pays",
            "age": "Âge (ans)", "spac": "SPAC",
        },
    )

with onglets[5]:
    presentation("savoir comment les chiffres sont calculés et jusqu'où on peut les croire.",
                 "les règles de calcul, les limites des données et un contrôle de solidité du classement des mois.",
                 "les années et les SPAC, à gauche (pour le tableau du bas).")
    st.subheader("Méthode")
    st.markdown(f"""
- **Gagnante** : rendement positif. **Coulée** : rendement de -80 % ou pire.
- **Score** : somme des anciennetés des gagnantes / somme des anciennetés de toutes les IPO.
  Ancienneté = {d.ANNEE_REFERENCE} - année d'IPO (2019 pèse 8, 2026 pèse 1).
- **SPAC** (exclues par défaut) : industrie « Shell Companies » sur la fiche, ou nom évocateur
  (« Acquisition »). Sans fiche : prix de 10 $ avec un nom typique, ou liste
  reconnue à la main. Cette partie est une estimation.
- Les IPO sans rendement connu n'entrent dans aucune mesure.
""")
    st.subheader("Limites")
    st.markdown(f"""
- **Secteur, pays et âge** ne sont connus que pour les sociétés avec une fiche
  ({int(tout['a_une_fiche'].sum())} sur {len(tout)}) : les sociétés disparues en ont moins souvent.
- **Sans fiche**, le rendement affiché peut être ancien.
- **Devenir des sociétés** (rachetée, radiée, renommée) : non analysé, le site réserve la liste
  complète à ses abonnés. On mesure donc les sociétés coulées, pas les radiées.
- **Ancienneté** : les IPO récentes ont eu moins de temps pour monter ou chuter.
- **Passé** : ces résultats ne garantissent rien pour un futur investissement.
""")
    st.subheader("Le classement change-t-il sans les sociétés sans fiche ?")
    base = tout[tout["annee"].between(*annees)]
    if not avec_spac:
        base = base[~base["spac"]]
    tous = d.resumer(base, "mois").set_index("mois")
    avec = d.resumer(base[base["a_une_fiche"]], "mois").set_index("mois")
    compare = pd.DataFrame({
        "IPO (toutes)": tous["nb"], "Score (toutes)": tous["score"], "Rang (toutes)": tous["score"].rank(ascending=False),
        "IPO (avec fiche)": avec["nb"], "Score (avec fiche)": avec["score"], "Rang (avec fiche)": avec["score"].rank(ascending=False),
    }).reindex(d.MOIS).round(2)
    st.caption("**Comment lire :** rang 1 = meilleur mois. Si un mois garde un rang proche dans les "
               "deux colonnes « Rang », son résultat est solide. S'il change beaucoup, il est fragile.")
    st.dataframe(compare, width="stretch")
