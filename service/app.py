"""API locale de consultation des scores et de rédaction de brouillons."""

import json
import os
from pathlib import Path
from threading import Lock
from time import perf_counter

from fastapi import FastAPI, HTTPException, Query
from openai import OpenAI, OpenAIError

app = FastAPI(title='Druides · Ciblage')
BASE = Path(os.environ.get('CIBLAGE_DONNEES', 'donnees'))
verrou = Lock()
metriques = {'relances': 0, 'erreurs_llm': 0, 'formats_llm_invalides': 0,
             'jetons': 0, 'duree_llm_ms': 0.0}
INVITATIONS = (
    'Nous vous invitons à consulter votre espace client pour retrouver vos informations de facturation.',
    'Vous pouvez consulter la rubrique Facturation de votre espace client.',
    'Pour faire le point sur votre facturation, vous pouvez consulter votre espace client.',
)
AIDES = (
    'Si vous avez une question, le service client peut vous accompagner.',
    'Pour toute question, vous pouvez contacter le service client.',
    'Le service client est à votre disposition si vous avez besoin d’aide.',
)


def construire_brouillon(contenu):
    try:
        choix = json.loads(contenu)
        invitation, aide = choix['invitation'], choix['aide']
        if (type(invitation) is not int or type(aide) is not int
                or not 1 <= invitation <= len(INVITATIONS) or not 1 <= aide <= len(AIDES)):
            raise ValueError('Indices hors des choix proposés')
        valide = True
    except (ValueError, KeyError, TypeError):
        invitation, aide = 1, 1
        valide = False
    texte = (
        'Objet : Votre espace client\n\nBonjour,\n\n'
        f'{INVITATIONS[invitation - 1]} {AIDES[aide - 1]}'
        '\n\nCordialement,\nLe service client'
    )
    return texte, valide


def charger(nom):
    try:
        return json.loads((BASE / nom).read_text(encoding='utf-8'))
    except (OSError, ValueError) as erreur:
        raise HTTPException(503, 'Export indisponible') from erreur


def trouver(scores, client):
    for ligne in scores:
        if ligne['client_id'] == client:
            return ligne
    raise HTTPException(404, 'Client inconnu')


@app.get('/sante')
def sante():
    return {'statut': 'ok', 'version': charger('scores.json')['version']}


@app.get('/score/{client}')
def score(client: str):
    return trouver(charger('scores.json')['scores'], client)


@app.get('/liste')
def liste(n: int = Query(100, ge=1, le=10000)):
    donnees = charger('scores.json')
    return donnees['scores'][:min(n, donnees['effectif_a_relancer'])]


@app.post('/relance/{client}')
def relance(client: str):
    donnees = charger('scores.json')
    trouver(donnees['scores'], client)
    candidats = donnees['scores'][:donnees['effectif_a_relancer']]
    if all(ligne['client_id'] != client for ligne in candidats):
        raise HTTPException(409, 'Client hors de la liste de relance')
    cle = os.environ.get('LLM_API_KEY', '')
    if not cle or cle == 'sk-or-xxxxxxxx':
        raise HTTPException(503, 'Clé LLM manquante')
    debut = perf_counter()
    try:
        with OpenAI(api_key=cle, base_url=os.environ['LLM_BASE_URL'], timeout=30, max_retries=1) as llm:
            reponse = llm.chat.completions.create(
                model=os.environ['LLM_MODEL'], max_tokens=64,
                response_format={'type': 'json_object'},
                messages=[{'role': 'user', 'content': (
                    'Compose un rappel préventif neutre en sélectionnant une invitation et une proposition '
                    'd’aide dans les listes numérotées. Réponds uniquement en JSON avec les clés '
                    'invitation et aide et deux indices entiers de 1 à 3. '
                    f'Invitations : {dict(enumerate(INVITATIONS, 1))}. '
                    f'Aide : {dict(enumerate(AIDES, 1))}.'
                )}],
            )
        texte, format_valide = construire_brouillon(reponse.choices[0].message.content)
    except (OpenAIError, IndexError, KeyError) as erreur:
        with verrou:
            metriques['erreurs_llm'] += 1
        raise HTTPException(502, 'Rédaction indisponible') from erreur
    with verrou:
        metriques['relances'] += 1
        metriques['formats_llm_invalides'] += int(not format_valide)
        metriques['jetons'] += reponse.usage.total_tokens if reponse.usage else 0
        metriques['duree_llm_ms'] += (perf_counter() - debut) * 1000
    return {'client_id': client, 'brouillon': texte}


@app.get('/stats')
def stats():
    donnees = charger('scores.json')
    with verrou:
        compteurs = metriques.copy()
    duree = compteurs.pop('duree_llm_ms')
    derive = BASE / 'derive.json'
    return {
        **compteurs, 'clients_scores': len(donnees['scores']), 'version': donnees['version'],
        'calcule_a': donnees['calcule_a'],
        'latence_moyenne_llm_ms': duree / max(1, compteurs['relances']),
        'cout_llm_estime': compteurs['jetons'] * float(os.environ.get('PRIX_PAR_MILLION_JETONS', 0)) / 1e6,
        'derive': charger('derive.json') if derive.exists() else None,
    }
