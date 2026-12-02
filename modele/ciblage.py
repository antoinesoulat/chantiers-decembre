"""Entraîne sur des cohortes historiques ou exporte les scores du champion."""

import argparse
import json
from datetime import datetime, timezone
from math import ceil
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from druides import lire, mlflow_pret, promouvoir

NOM = 'ciblage-risque'
COLONNES = ['nb_echeances', 'montant_echu', 'nb_non_reglees', 'nb_reglees_en_retard', 'nb_tickets']
CONTEXTE = ['commune_cle', 'type_client']
MODELE = Path('service/modeles/ciblage.joblib')
SCORES = Path('service/donnees/scores.json')
ETAT = Path('etat/champion-ciblage.json')


def ecrire_json(chemin, objet):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix('.tmp')
    temporaire.write_text(json.dumps(objet, ensure_ascii=False), encoding='utf-8')
    temporaire.replace(chemin)


def precision_top(validation, probabilites):
    classement = validation.assign(score=probabilites).sort_values(
        ['score', 'client_id'], ascending=[False, True]
    )
    return classement.head(ceil(len(classement) * .05)).impaye.mean()


def entrainer(donnees):
    historique = donnees[~donnees.est_scoring].dropna(subset=['impaye'])
    date_validation = historique.date_reference.max()
    validation = historique[historique.date_reference == date_validation]
    # À la date de validation, toutes les cibles d'entraînement doivent être observables.
    fin_cibles = historique.date_reference + pd.DateOffset(months=3)
    apprentissage = historique[fin_cibles <= date_validation]
    if apprentissage.impaye.nunique() != 2 or validation.impaye.nunique() != 2:
        raise SystemExit('Historique insuffisant : deux classes requises dans chaque partition temporelle.')
    mlflow = mlflow_pret('ciblage')
    candidats = [
        ('facturation', COLONNES[:-1], []),
        ('facturation-et-contacts', COLONNES, []),
        ('avec-commune-et-type', COLONNES, CONTEXTE),
    ]
    for nom, colonnes, contexte in candidats:
        numerique = make_pipeline(SimpleImputer(strategy='median'), StandardScaler())
        transformations = [('historique', numerique, colonnes)]
        if contexte:
            transformations.append(('contexte', OneHotEncoder(handle_unknown='ignore'), contexte))
        modele = make_pipeline(ColumnTransformer(transformations), LogisticRegression(max_iter=1000))
        with mlflow.start_run(run_name=nom):
            modele.fit(apprentissage, apprentissage.impaye.astype(int))
            precision = precision_top(validation, modele.predict_proba(validation)[:, 1])
            mlflow.log_params({'variables': ','.join(colonnes + contexte),
                               'date_validation': str(date_validation.date()),
                               'effectif_validation': len(validation)})
            mlflow.log_metrics({'precision_top_5': precision, 'prevalence': validation.impaye.mean()})
            # Le candidat utilisant des proxys géographiques reste réservé à la comparaison.
            mlflow.sklearn.log_model(modele, artifact_path='modele',
                                     registered_model_name=None if contexte else NOM)
    champion = promouvoir(NOM, 'precision_top_5', MODELE)
    ecrire_json(ETAT, champion)


def exporter(donnees):
    population = donnees[donnees.est_scoring][['client_id', *COLONNES]].copy()
    if population.empty:
        raise SystemExit('Aucun client à scorer.')
    if not MODELE.exists() or not ETAT.exists():
        raise SystemExit('Aucun champion. Exécuter modele/ciblage.py --entrainer.')
    champion = json.loads(ETAT.read_text(encoding='utf-8'))
    population['score'] = joblib.load(MODELE).predict_proba(population)[:, 1]
    population = population[['client_id', 'score']].sort_values(['score', 'client_id'], ascending=[False, True])
    liste = population.head(ceil(len(population) * .05))
    sortie = Path('sortie/clients_a_relancer.csv')
    sortie.parent.mkdir(parents=True, exist_ok=True)
    liste.to_csv(sortie, index=False)
    ecrire_json(SCORES, {
        'version': champion['version'],
        'calcule_a': datetime.now(timezone.utc).isoformat(),
        'effectif_a_relancer': len(liste),
        'scores': population.to_dict(orient='records'),
    })
    audit = donnees[donnees.est_scoring][['client_id', 'commune_cle']].fillna({'commune_cle': 'inconnue'})
    comparaison = pd.concat({
        'population': audit.commune_cle.value_counts(),
        'top_5': audit[audit.client_id.isin(liste.client_id)].commune_cle.value_counts(),
    }, axis=1).fillna(0).astype(int)
    comparaison['part_population'] = comparaison.population / len(audit)
    comparaison['part_top_5'] = comparaison.top_5 / len(liste)
    comparaison.to_csv('sortie/comparaison_communes.csv')

    # Le chèque énergie sert à mesurer la composition du classement, hors scoring.
    beneficiaires = set(lire(
        '''select distinct client_id
           from staging.stg_paiements
           where montant_cheque_energie > 0 and date_emission <= current_date'''
    ).client_id)
    groupes = {'population': population, 'top_5': liste}
    lignes = []
    for groupe, clients in groupes.items():
        effectif = int(clients.client_id.isin(beneficiaires).sum())
        lignes.append({
            'groupe': groupe,
            'effectif': len(clients),
            'beneficiaires_observes': effectif,
            'part_beneficiaires_observes': effectif / len(clients),
        })
    pd.DataFrame(lignes).to_csv('sortie/comparaison_cheque_energie.csv', index=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entrainer', action='store_true')
    args = parser.parse_args()
    donnees = lire('select * from marts.variables_ciblage')
    if args.entrainer:
        entrainer(donnees)
    exporter(donnees)
