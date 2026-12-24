# Sur quelle IPO miser ?

Projet de scraping en Python (travail de groupe) : les IPO américaines de 2019 à 2026, à partir de stockanalysis.com.

| Fichier | Rôle |
|---|---|
| `scrape_ipos.py` | liste des IPO, une page par année |
| `scrape_profils.py` | fiche de chaque société dont le symbole est cliquable |
| `dashboard/` | nettoyage des données et tableau de bord Streamlit |

## Lancer (Python 3.11 ou plus)

    python3 -m venv .venv
    source .venv/bin/activate      # Windows : .venv\Scripts\activate
    pip install requests beautifulsoup4 -r dashboard/requirements.txt
    python scrape_ipos.py          # écrit les CSV des IPO
    python scrape_profils.py       # écrit les CSV des fiches (long)
    streamlit run dashboard/app.py

Les données brutes ne sont pas publiées. Le site évoluant, les chiffres relevés plus tard peuvent différer de ceux du rapport.
