"""Lecture, nettoyage, fusion des CSV et calculs du projet IPO."""
from pathlib import Path

import pandas as pd

MOIS = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc"]
TRANCHES_AGE = ["0-4 ans", "5-9 ans", "10-19 ans", "20 ans et +"]
TRANCHES_PRIX = ["moins de 8 $", "8 à 15 $", "15 à 25 $", "25 $ et +"]
ANNEE_REFERENCE = 2027  # une IPO de 2026 pèse 1, une IPO de 2019 pèse 8
FICHIER_LISTE = "ipos_2019_2026.csv"
# SPAC sans fiche dont le nom ne suit aucun motif : reconnues à la main
SPAC_A_LA_MAIN = [
    "Ajax I", "Reinvent Technology Partners", "Reinvent Technology Partners Z",
    "Gores Holdings V, Inc.", "Gores Metropoulos", "GigCapital2, Inc.", "GigCapital3, Inc.",
    "GigCapital5, Inc.", "Empower Ltd.", "Ribbit LEAP, Ltd.", "CM Life Sciences, Inc.",
    "dMY Technology Group", "dMY Squared Technology Group, Inc.", "Holicity, Inc.",
    "CC Neuberger Principal Holdings I", "DiamondPeak Holdings", "Juniper Industrial Holdings, Inc.",
    "NavSight Holdings, Inc.", "Population Health Investment Co., Inc.", "Vy Global Growth",
    "Bridgetown Holdings Limited", "Cantor Equity Partners, Inc.", "SilverSPAC, Inc.",
    "Chain Bridge I", "ScION Tech Growth I", "Kins Technology Group, Inc.",
    "7GC & Co. Holdings, Inc.", "bleuacacia ltd.", "ClimateRock", "Yunhong International",
    "Fellazo, Inc.", "Globalink Investment Inc.", "ST Energy Transition I Ltd.",
    "Aimei Health Technology Co., Ltd", "AGBA Group Holding Limited", "One",
]
ICI = Path(__file__).parent
# On cherche les CSV dans dashboard/data/, puis dans le dossier au-dessus
DOSSIERS = [ICI / "data", ICI.parent]


def trouver_csv():
    """Renvoie (liste des IPO, liste des fiches) ou None si les fichiers sont absents."""
    for dossier in DOSSIERS:
        liste = dossier / FICHIER_LISTE
        fiches = sorted(dossier.glob("ipos_*_profiles.csv"))
        if liste.exists() and fiches:
            return liste, fiches
    return None


def en_nombre(colonne):
    """'$10.00', '-1.00%', '4,817.75%' ou '-' deviennent des nombres (ou vide)."""
    texte = colonne.astype(str).str.replace(r"[$,%]", "", regex=True)
    return pd.to_numeric(texte, errors="coerce")


def preparer(fichier_liste, fichiers_fiches):
    """Une ligne par IPO, avec les informations de la fiche quand elle existe."""
    ipos = pd.read_csv(fichier_liste)
    fiches = pd.concat([pd.read_csv(f) for f in fichiers_fiches], ignore_index=True)

    # Un symbole boursier peut être réutilisé : on relie sur symbole + date d'IPO
    colonnes = ["Symbol", "IPO Date", "Country", "Founded", "Industry", "Sector", "CEO"]
    t = ipos.merge(fiches[colonnes], on=["Symbol", "IPO Date"], how="left", validate="many_to_one")

    # Quelques fiches ont une date différente de la liste : on les relie par symbole + nom
    par_nom = fiches.set_index(["Symbol", "Company Name"])
    for i, ligne in t[t["Sector"].isna()].iterrows():
        cle = (ligne["Symbol"], ligne["Company Name"])
        if cle in par_nom.index:
            for colonne in ["Country", "Founded", "Industry", "Sector", "CEO"]:
                t.loc[i, colonne] = par_nom.loc[[cle], colonne].iloc[0]

    t = t.rename(columns={
        "Year": "annee", "Symbol": "symbole", "Company Name": "nom", "Country": "pays",
        "Industry": "industrie", "Sector": "secteur", "CEO": "dirigeant",
    })
    t["date_ipo"] = pd.to_datetime(t["IPO Date"], format="%b %d, %Y")
    t["mois"] = t["date_ipo"].dt.month.map(lambda n: MOIS[n - 1])
    t["prix_ipo"] = en_nombre(t["IPO Price"])
    t["prix_actuel"] = en_nombre(t["Current"])
    t["rendement"] = en_nombre(t["Return"])
    # une fiche peut exister mais être presque vide : on compare les symboles
    # (symbole réutilisé possible : on exige aussi la même date ou le même nom)
    par_date = set(zip(fiches["Symbol"], fiches["IPO Date"]))
    noms = set(zip(fiches["Symbol"], fiches["Company Name"]))
    t["a_une_fiche"] = [(s, jour) in par_date or (s, n) in noms
                        for s, jour, n in zip(t["symbole"], t["IPO Date"], t["nom"])]

    # SPAC = coquille cotée pour racheter une autre société. Trois indices :
    nom = t["nom"]
    par_fiche = t["industrie"] == "Shell Companies"
    par_le_nom = nom.str.contains(r"acquisition|\bSPAC\b|blank check", case=False)
    # sans fiche : prix de 10 $ et nom typique ("... Corp II", "... Capital ...")
    motif = r"merger|\bcapital\b|\bcorp(?:oration)?\.?(?:\s+(?:[IVX]+|\d))?$|\s[IVX]{2,4}\b"
    par_le_prix = (t["prix_ipo"] == 10) & nom.str.contains(motif, case=False)
    # (seulement sans fiche : quand la fiche donne l'industrie, c'est elle qui compte)
    par_le_prix = par_le_prix & t["industrie"].isna()
    t["spac"] = par_fiche | par_le_nom | par_le_prix | (nom.isin(SPAC_A_LA_MAIN) & ~t["a_une_fiche"])

    age = t["annee"] - pd.to_numeric(t["Founded"], errors="coerce")
    t["age"] = age.where(age >= 0)
    t["tranche_age"] = pd.cut(t["age"], [-1, 4, 9, 19, 10000], labels=TRANCHES_AGE).astype(object)
    t["tranche_prix"] = pd.cut(t["prix_ipo"], [0, 7.999, 14.999, 24.999, 1e9],
                               labels=TRANCHES_PRIX).astype(object)
    return t


def resumer(t, colonne):
    """Les mesures du projet pour chaque valeur de `colonne` (mois, secteur, pays...)."""
    connus = t.dropna(subset=["rendement", colonne]).copy()
    connus["anciennete"] = ANNEE_REFERENCE - connus["annee"]
    connus["gagnante"] = connus["rendement"] > 0
    connus["coulee"] = connus["rendement"] <= -80
    connus["poids_gagnant"] = connus["anciennete"] * connus["gagnante"]
    g = connus.groupby(colonne)
    res = pd.DataFrame({
        "nb": g.size(),
        "score": g["poids_gagnant"].sum() / g["anciennete"].sum(),
        "median": g["rendement"].median(),
        "gagnantes": g["gagnante"].mean() * 100,
        "coulees": g["coulee"].mean() * 100,
    })
    return res.reset_index()


def regularite(t):
    """Pour chaque mois : nombre d'années où il fait mieux que la médiane de son année."""
    connus = t.dropna(subset=["rendement"])
    par_mois = connus.groupby(["annee", "mois"])["rendement"].median().reset_index()
    mediane_annee = connus.groupby("annee")["rendement"].median()
    par_mois["mieux"] = par_mois["rendement"] > par_mois["annee"].map(mediane_annee)
    g = par_mois.groupby("mois")["mieux"]
    return pd.DataFrame({"annees_au_dessus": g.sum(), "annees_observees": g.size()}).reset_index()
