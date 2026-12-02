"""Mesure la dérive et remplit la boîte de brouillons une fois par client."""

import json
import os
from datetime import datetime, timezone
from math import log
from pathlib import Path
from urllib.parse import quote

import requests

DONNEES = Path('service/donnees')
SORTIE = Path('sortie/relances.jsonl')
SERVICE = os.environ.get('SERVICE_URL', 'http://localhost:8000').rstrip('/')


def distribution(scores):
    classes = [0] * 10
    for ligne in scores:
        classes[min(9, int(ligne['score'] * 10))] += 1
    # Pseudo-effectif de 0,5 par classe pour les classes vides.
    return [(effectif + .5) / (len(scores) + 5) for effectif in classes]


def surveiller(export):
    chemin = DONNEES / 'derive.json'
    actuel = distribution(export['scores'])
    precedent = json.loads(chemin.read_text(encoding='utf-8')) if chemin.exists() else {}
    if precedent.get('calcule_a') == export['calcule_a']:
        return
    reference = precedent.get('distribution') if precedent.get('version') == export['version'] else None
    indice = sum((p - q) * log(p / q) for p, q in zip(actuel, reference)) if reference else None
    statut = 'reference'
    if indice is not None:
        statut = 'alerte' if indice > .25 else 'stable' if indice < .10 else 'a_surveiller'
        if statut == 'alerte':
            with Path('logs/alertes.log').open('a', encoding='utf-8') as journal:
                journal.write(f"{export['calcule_a']} PSI={indice:.4f} version={export['version']}\n")
    bilan = {'psi': indice, 'statut': statut, 'version': export['version'],
             'calcule_a': export['calcule_a'], 'distribution': actuel}
    tmp = chemin.with_suffix('.tmp')
    tmp.write_text(json.dumps(bilan), encoding='utf-8')
    tmp.replace(chemin)


def rediger(export):
    deja = SORTIE.read_text(encoding='utf-8') if SORTIE.exists() else ''
    traites = {json.loads(ligne)['client_id'] for ligne in deja.splitlines() if ligne.strip()}
    limite = int(os.environ.get('MAX_PAR_PASSAGE', '5'))
    if limite < 0:
        raise SystemExit('MAX_PAR_PASSAGE doit être positif ou nul.')
    candidats = [ligne for ligne in export['scores'][:export['effectif_a_relancer']]
                 if ligne['client_id'] not in traites]
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        for ligne in candidats[:limite]:
            client = ligne['client_id']
            reponse = session.post(f"{SERVICE}/relance/{quote(client, safe='')}", timeout=75)
            if not reponse.ok:
                raise SystemExit(f'Service de rédaction indisponible (HTTP {reponse.status_code}).')
            brouillon = reponse.json()
            brouillon['cree_a'] = datetime.now(timezone.utc).isoformat()
            deja += json.dumps(brouillon, ensure_ascii=False) + '\n'
            tmp = SORTIE.with_suffix('.tmp')
            tmp.write_text(deja, encoding='utf-8')
            tmp.replace(SORTIE)


if __name__ == '__main__':
    export = json.loads((DONNEES / 'scores.json').read_text(encoding='utf-8'))
    surveiller(export)
    rediger(export)
