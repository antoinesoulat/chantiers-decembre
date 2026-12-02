"""Ingestion de l'API Service Client dans DuckDB (kit de départ, session 2).

    python ingestion/ingerer.py            # incrémental (le premier passage récupère tout)
    python ingestion/ingerer.py --tout     # tout récupérer à nouveau

Variables d'environnement (fichier .env) :
    DRUIDES_URL     adresse de l'API
    DRUIDES_JETON   jeton de l'équipe
    DUCKDB          chemin de la base (défaut : data/druides.duckdb)

Chaque ressource arrive dans une table brute `raw.<ressource>` : une ligne par
document reçu, le JSON tel quel, et l'heure de réception. On n'écrase rien, on
ajoute : c'est dbt qui dédoublonne et nettoie (dossier dbt/).

Une seule ingestion par équipe : la limite de débit (40 requêtes par minute)
est partagée par tous ceux qui utilisent le même jeton.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd
import requests

URL = os.environ.get("DRUIDES_URL", "https://gil.alwaysdata.net").rstrip("/")
JETON = os.environ.get("DRUIDES_JETON", "")
BASE = os.environ.get("DUCKDB", "data/druides.duckdb")
PAGE = 200            # l'API tronque à 200, quoi qu'en dise la documentation
PAR_MINUTE = int(os.environ.get("DRUIDES_PAR_MINUTE", 35))   # sous la limite de 40, pour garder de la marge

# ressource -> (chemin, champ qui sert de repère pour l'incrémental, ou None)
RESSOURCES = {
    "tickets": ("/v1/tickets", "date_maj"),
    "clients": ("/v1/clients", None),
    "agents": ("/v1/agents", None),
    "jeu_de_test": ("/v1/jeu-de-test", None),
    "paiements": ("/v1/paiements", "date_maj"),
    "echanges": ("/v1/echanges", "date_envoi"),
    "base_connaissances": ("/v1/base-connaissances", None),
}

_appels = []


def attendre_debit():
    """Pas plus de PAR_MINUTE appels sur 60 secondes glissantes."""
    maintenant = time.time()
    while _appels and _appels[0] < maintenant - 60:
        _appels.pop(0)
    if len(_appels) >= PAR_MINUTE:
        time.sleep(60 - (maintenant - _appels[0]) + 0.5)
    _appels.append(time.time())


def appeler(chemin, params):
    """GET avec reprise : 429 -> on attend la minute suivante ; 503, 500 ou réseau -> attente croissante."""
    for essai in range(8):
        attendre_debit()
        try:
            r = requests.get(URL + chemin, params=params, timeout=30,
                             headers={"Authorization": f"Bearer {JETON}"})
        except requests.RequestException as e:
            print(f"  réseau ({e.__class__.__name__}), nouvel essai", file=sys.stderr)
            time.sleep(2 ** essai)
            continue
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(61 - time.time() % 60)          # fenêtre d'une minute calendaire, pas de Retry-After
            continue
        if r.status_code in (500, 502, 503, 504):
            time.sleep(min(2 ** essai, 30))
            continue
        raise SystemExit(f"{chemin} : erreur {r.status_code} {r.text[:200]}")
    raise SystemExit(f"{chemin} : abandon après 8 essais")


def recuperer(chemin, filtres=None):
    """Toutes les pages, par décalage, jusqu'à épuisement."""
    docs, offset = [], 0
    while True:
        rep = appeler(chemin, {**(filtres or {}), "offset": offset, "limit": PAGE})
        docs += rep["data"]
        offset += rep["count"]
        if rep["count"] == 0 or offset >= rep["total"]:
            return docs


def main():
    tout = "--tout" in sys.argv
    if not JETON:
        raise SystemExit("DRUIDES_JETON manquant (voir .env)")
    Path(BASE).parent.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(BASE)
    db.execute("CREATE SCHEMA IF NOT EXISTS raw")
    db.execute("CREATE TABLE IF NOT EXISTS raw._reperes (ressource VARCHAR PRIMARY KEY, depuis VARCHAR)")
    recu_a = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    selection = os.environ.get("DRUIDES_RESSOURCES")
    noms = selection.split(",") if selection else RESSOURCES
    inconnues = set(noms) - RESSOURCES.keys()
    if inconnues:
        raise SystemExit(f"Ressources inconnues : {', '.join(sorted(inconnues))}")
    for nom in noms:
        chemin, repere = RESSOURCES[nom]
        db.execute(f"CREATE TABLE IF NOT EXISTS raw.{nom} (id VARCHAR, doc JSON, recu_a VARCHAR)")
        depuis = None
        if repere and not tout:
            row = db.execute("SELECT depuis FROM raw._reperes WHERE ressource = ?", [nom]).fetchone()
            depuis = row[0] if row else None
        debut = time.time()
        docs = recuperer(chemin, {"modifie_depuis": depuis} if depuis else None)
        if not repere or tout:
            db.execute(f"DELETE FROM raw.{nom}")     # référentiels : on remplace
        if docs:   # insertion en bloc (executemany est très lent avec DuckDB)
            lot = pd.DataFrame({"id": [d.get("id") for d in docs],
                                "doc": [json.dumps(d, ensure_ascii=False) for d in docs], "recu_a": recu_a})
            db.execute(f"INSERT INTO raw.{nom} SELECT id, doc::JSON, recu_a FROM lot")
        if repere:
            valeurs = [d.get(repere) for d in docs if isinstance(d.get(repere), str)]
            nouveau = max(valeurs + ([depuis] if depuis else []), default=depuis)
            if nouveau:
                db.execute("INSERT OR REPLACE INTO raw._reperes VALUES (?, ?)", [nom, nouveau])
        print(f"{nom:20} {len(docs):6} documents  ({time.time() - debut:.0f} s)"
              + (f"  depuis {depuis}" if depuis else ""), flush=True)
    db.close()


if __name__ == "__main__":
    main()
