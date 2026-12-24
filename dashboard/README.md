# Dashboard IPO

## Lancer
Il faut **Python 3.11 ou plus** (testé avec 3.13).

    python3 -m venv .venv
    source .venv/bin/activate      # Windows : .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py

## Données
Les CSV ne sont pas publiés. Le dashboard les cherche dans `data/`, puis dans le dossier
au-dessus. S'ils sont absents, on peut les déposer directement dans la page.
