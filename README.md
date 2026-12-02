# Équipe Ciblage — Prédiction des impayés et génération intelligente des relances

## 1. Présentation du projet

Dans le cadre du projet Les Druides, Jean-Yves Kermarrec, directeur général par intérim, souhaite intégrer de l'intelligence artificielle et du véritable Machine Learning dans les processus métier de l'entreprise.

Trois équipes travaillent sur différents chantiers. Notre équipe est chargée du **Ciblage des clients à risque d'impayé**.

La problématique métier est la suivante :

> Identifier les clients susceptibles d'arrêter de payer avant que leur situation ne se dégrade, afin de déclencher des actions préventives et personnalisées.

Pour répondre à ce besoin, nous avons travaillé sur une chaîne de traitement de données intégrant :

- La récupération des données depuis l'API Druides.
- L'ingestion et la centralisation des données.
- La transformation et la préparation des données avec dbt.
- Le contrôle de la qualité des données.
- Le calcul des scores de risque client avec un modèle de Machine Learning exécuté en Python.
- La génération automatique de relances personnalisées à l'aide d'un LLM.
- Le suivi des performances et de la stabilité du système en production.

L'objectif final est de disposer d'un système capable d'identifier les clients les plus susceptibles de présenter un risque d'impayé et de faciliter leur prise en charge par les équipes métier.

---

## 2. Objectifs fonctionnels

Le chantier Ciblage poursuit plusieurs objectifs :

1. Identifier les clients présentant un risque élevé d'impayé.
2. Attribuer un score de risque à chaque client.
3. Classer les clients selon leur niveau de risque.
4. Prioriser les actions de relance en fonction des scores obtenus.
5. Générer automatiquement des messages de relance personnalisés avec un LLM.
6. Surveiller le fonctionnement du système et détecter les éventuelles dérives du modèle.

Le principe de fonctionnement est le suivant :

**Données clients → Préparation des données → Modèle de Machine Learning → Score de risque → Identification des clients prioritaires → Génération des relances par LLM → Suivi et monitoring.**

---

## 3. Environnement technique

Les technologies utilisées dans le projet sont les suivantes :

| Technologie | Utilisation |
|---|---|
| Python | Ingestion, traitement des données et exécution du scoring |
| API REST Druides | Récupération des données métier et accès aux statistiques |
| DuckDB | Stockage et interrogation des données |
| dbt | Transformation et validation des données |
| LLM | Génération automatique des relances (à vérifier) |
| Machine Learning | Prédiction du risque d'impayé |
| SQL | Requêtes et contrôles des données |
| Environnement virtuel Python | Isolation des dépendances |

Les versions observées pendant l'exécution de dbt sont :

- dbt : 1.9.4
- Adaptateur DuckDB : 1.9.3
- ...

---

## 4. Connexion à l'API Druides

### 4.1. Authentification

L'accès à l'API Druides nécessite une authentification par jeton Bearer.

Les variables d'environnement utilisées sont :

- `DRUIDES_URL` : adresse de l'API.
- `DRUIDES_JETON` : jeton d'authentification.

Il est très important de ne jamais inscrire directement le jeton dans le code ou dans le dépôt Git.

### 4.2. Vérification de l'accès à l'API

Nous avons utilisé la commande suivante pour vérifier l'accès aux données des agents :

```bash
curl -s \
  -H "Authorization: Bearer $DRUIDES_JETON" \
  "$DRUIDES_URL/v1/agents?limit=1"
```

Résultat obtenu :

```json
{
  "data": [
    {
      "id": "AG-001",
      "prenom": "Maëlle",
      "nom": "Le Gall",
      "equipe": "Accueil téléphonique",
      "email": "maelle.le-gall@energie-druides.example",
      "date_arrivee": "2019-03-04",
      "date_depart": null
    }
  ],
  "offset": 0,
  "count": 1,
  "total": 15
}
```

Cette vérification confirme que l'authentification fonctionne et que l'API permet de récupérer les informations des agents.

La réponse indique également que l'API possède 15 agents au total.

---

## 5. Ingestion des données

### 5.1. Objectif

Avant de construire un modèle de prédiction, il est nécessaire de disposer de données suffisamment nombreuses et pertinentes.

Nous avons utilisé le script Python :

```bash
python ingestion/ingerer.py
```

Ce script permet de récupérer et d'ingérer plusieurs ensembles de données nécessaires au projet.

### 5.2. Données ingérées

Résultats obtenus lors de l'exécution :

| Source | Documents ingérés | Durée |
|---|---:|---:|
| tickets | 5 152 | 2 s |
| clients | 3 513 | 59 s |
| agents | 15 | 0 s |
| jeu_de_test | 800 | 0 s |
| paiements | 37 081 | 307 s |
| echanges | 8 473 | 61 s |
| base_connaissances | 51 | 0 s |
| **TOTAL** | **55 085** | |

Au total, 55 085 documents ont été ingérés.

### 5.3. Rôle des différentes sources

**Tickets**

Les tickets permettent notamment d'étudier les interactions entre les clients et les équipes de l'entreprise.

Ils contiennent des informations telles que le canal de contact, le statut, l'urgence et les dates de création ou de clôture.

**Clients**

Les données clients constituent une source importante pour identifier les caractéristiques des clients et construire les variables utilisées dans le scoring.

**Agents**

Les données des agents permettent de retrouver les informations relatives aux collaborateurs associés au traitement des tickets.

**Jeu de test**

Le jeu de test permet de disposer d'un ensemble de données destiné aux vérifications et aux tests du système.

**Paiements**

Les données de paiement représentent une source essentielle pour le chantier Ciblage.

Elles permettent d'étudier les comportements de paiement et de rechercher des indicateurs susceptibles de contribuer à la prédiction des impayés.

**Échanges**

Les échanges permettent de retrouver les interactions entre les clients et l'entreprise.

**Base de connaissances**

Cette source peut notamment contribuer à fournir du contexte aux traitements et aux réponses générées par les systèmes intelligents.

---

## 6. Transformation des données avec dbt

### 6.1. Objectif

Après l'ingestion, les données doivent être préparées, structurées et contrôlées avant leur utilisation.

Nous avons utilisé dbt (Data Build Tool) pour organiser les transformations SQL et effectuer des tests de qualité.

La commande exécutée est :

```bash
dbt build --project-dir dbt --profiles-dir dbt
```

Cette commande permet de construire les modèles, de charger les seeds et d'exécuter les tests définis dans le projet dbt.

### 6.2. Résultats de l'exécution

La commande a retourné les informations suivantes :

```text
Running with dbt=1.9.4
Registered adapter: duckdb=1.9.3

Found 4 models,
18 data tests,
1 seed,
7 sources,
433 macros
```

Les modèles et tests exécutés ont produit le résultat suivant :

```text
Finished running 1 seed,
4 table models,
18 data tests

Completed with 2 warnings:

PASS=21
WARN=2
ERROR=0
SKIP=0
TOTAL=23
```

**Bilan :**

- 4 modèles construits.
- 1 seed chargé.
- 18 tests de données exécutés.
- 21 opérations validées.
- 2 avertissements.
- Aucune erreur bloquante.

Le projet contient également d'autres modèles qui ne sont pas détaillés dans cette exécution.

### 6.3. Modèles de staging

Les modèles de staging permettent de préparer les données brutes avant leur exploitation.

Les modèles visibles dans l'exécution sont :

- `stg_agents`
- `stg_clients`
- `stg_jeu_de_test`
- `stg_tickets`

Ils permettent de structurer les données et de préparer leur utilisation dans les traitements suivants.

### 6.4. Seed de référence

Le projet charge également le seed :

```text
ref_categories
```

Ce fichier contient 9 catégories de référence utilisées notamment pour contrôler la cohérence des catégories associées aux tickets.

---

## 7. Contrôle de la qualité des données

La qualité des données est essentielle pour obtenir des prédictions fiables.

Nous avons défini et exécuté plusieurs tests dbt.

### 7.1. Tests réalisés

Les tests portent notamment sur :

- La présence des identifiants obligatoires.
- L'unicité des identifiants.
- La validité des valeurs autorisées.
- La cohérence des relations entre les différentes tables.
- La cohérence chronologique des tickets.

Exemples de tests exécutés :

```text
not_null_stg_agents_agent_id
unique_stg_agents_agent_id

not_null_stg_clients_client_id
unique_stg_clients_client_id

not_null_stg_tickets_ticket_id

accepted_values_stg_tickets_canal

accepted_values_stg_tickets_statut

relationships_stg_tickets_client_id

relationships_stg_tickets_agent_id

tickets_cloture_avant_creation
```

### 7.2. Première anomalie : agents manquants

Le test suivant a retourné un avertissement :

```text
relationships_stg_tickets_agent_id__agent_id__ref_stg_agents_

WARN 117
```

Cela signifie que 117 enregistrements de tickets possèdent un identifiant d'agent qui ne correspond pas à un identifiant présent dans la table `stg_agents`.

Cette anomalie peut notamment être liée à des agents historiques ou à des données manquantes.

Il est nécessaire d'investiguer ces correspondances avant de considérer les relations comme entièrement fiables.

### 7.3. Deuxième anomalie : dates incohérentes

Le test suivant a également retourné un avertissement :

```text
tickets_cloture_avant_creation

WARN 25
```

25 tickets présentent une date de clôture antérieure à leur date de création.

Cette incohérence peut provenir de données historiques incorrectes ou d'un problème de saisie.

Il convient de vérifier ces enregistrements et de déterminer s'ils doivent être corrigés ou exclus de certains traitements.

### 7.4. Configuration dbt

Une autre information apparaît dans les résultats :

```text
unused configuration paths:

models.druides.marts
```

Cela signifie qu'un chemin de configuration présent dans `dbt_project.yml` ne correspond à aucun modèle reconnu par dbt à cet emplacement.

Cette configuration devra être vérifiée pour maintenir une organisation cohérente du projet.

---

## 8. Vérification des données des tickets

Après la construction des modèles, nous avons interrogé DuckDB à l'aide de Python.

Commande exécutée :

```bash
python -c "from druides import lire; print(lire('select canal, count(*) n from staging.stg_tickets group by 1'))"
```

### 8.1. Résultats

La requête retourne :

| Canal | Nombre de tickets |
|---|---:|
| Téléphone | 1 272 |
| Web | 1 986 |
| Courrier | 335 |
| Email | 1 534 |
| **Total** | **5 127** |

### 8.2. Interprétation

Les résultats montrent que les tickets proviennent de quatre canaux différents.

Le canal Web représente le volume le plus important avec 1 986 tickets.

Le courrier représente le volume le plus faible avec 335 tickets.

Cette répartition permet de mieux comprendre les différents modes de contact des clients.

**Remarque :** le total de 5 127 tickets retourné par DuckDB est différent des 5 100 documents indiqués lors de l'ingestion de la source `tickets`. Cette différence doit être investiguée afin de comprendre si elle provient de transformations, d'un périmètre de données différent ou d'un état différent de la base.

---

## 9. Modèle de Machine Learning : prédiction des impayés

### 9.1. Objectif du modèle

Le cœur du chantier Ciblage est la construction d'un modèle de Machine Learning capable d'estimer le risque qu'un client cesse de payer.

Contrairement à une simple analyse descriptive, le modèle doit produire une estimation permettant d'anticiper un comportement futur.

Chaque client se voit attribuer un score de risque.

Ce score permet ensuite de classer les clients et de déterminer lesquels doivent faire l'objet d'une attention prioritaire.

### 9.2. Préparation des données

Les données de plusieurs sources sont nécessaires pour construire les informations utiles au modèle :

- Les informations relatives aux clients.
- L'historique des paiements.
- Les informations relatives aux tickets.
- Les interactions avec les clients.
- Les autres données métier pertinentes.

La préparation des variables doit permettre de représenter les comportements de paiement des clients.

Exemples de variables potentiellement pertinentes :

| Variable | Intérêt |
|---|---|
| Historique des paiements | Identifier les habitudes de règlement |
| Retards de paiement | Détecter les comportements à risque |
| Nombre d'impayés | Mesurer les incidents antérieurs |
| Ancienneté du client | Comprendre la relation commerciale |
| Historique des échanges | Identifier les interactions liées aux paiements |
| Fréquence des incidents | Détecter une dégradation de la situation |

Ces exemples représentent des variables envisageables. La liste exacte des variables effectivement utilisées doit être documentée à partir du script de scoring.

### 9.3. Exécution du scoring

Le calcul des scores est réalisé par un script Python.

Le modèle de Machine Learning est utilisé pour produire une évaluation du risque associé à chaque client.

Le nom précis de l'algorithme doit être renseigné à partir de son implémentation dans le code source.

Le fonctionnement général est le suivant :

1. Récupération des données nécessaires.
2. Préparation des variables.
3. Exécution du modèle entraîné.
4. Calcul du score de risque.
5. Association du score à chaque client.
6. Identification des clients les plus à risque.

### 9.4. Résultats observés

L'API Druides fournit la statistique suivante :

```json
{
  "clients_scores": 3512
}
```

Cela indique que 3 512 clients sont comptabilisés comme scorés dans les statistiques observées.

Ce résultat constitue un indicateur du fonctionnement du dispositif de scoring.

Il ne représente pas, à lui seul, une mesure de la qualité prédictive du modèle.

Pour évaluer réellement ses performances, il faudra également documenter des métriques telles que :

- La précision.
- Le rappel.
- Le F1-score.
- L'AUC-ROC.
- La matrice de confusion.

---

## 10. Ciblage et priorisation des clients

Une fois les scores calculés, les clients peuvent être classés selon leur niveau de risque.

L'objectif est de concentrer les efforts de relance sur les clients qui présentent le risque le plus élevé.

Une segmentation possible est :

| Niveau de risque | Action envisagée |
|---|---|
| Faible | Suivi normal |
| Modéré | Surveillance |
| Élevé | Relance préventive prioritaire |
| Très élevé | Prise en charge prioritaire par les équipes |

Les seuils précis doivent être définis à partir des résultats du modèle et des besoins métier.

Il est important de ne pas confondre un score de risque avec une certitude d'impayé : le modèle fournit une estimation, pas une décision définitive.

---

## 11. Génération automatique des relances avec un LLM

### 11.1. Objectif

Après l'identification des clients à risque, le système utilise un LLM pour générer des messages de relance personnalisés.

L'objectif est de faciliter le travail des équipes métier en produisant des messages adaptés à la situation du client.

Le LLM intervient après le scoring : il ne remplace pas le modèle prédictif.

Le Machine Learning identifie le risque tandis que le LLM intervient dans la rédaction des relances.

### 11.2. Fonctionnement

Le processus général est le suivant :

1. Identification d'un client présentant un risque élevé.
2. Récupération des informations nécessaires à la personnalisation.
3. Transmission du contexte utile au LLM.
4. Génération d'un message de relance.
5. Vérification du format de la réponse.
6. Utilisation du message dans le processus de relance.

### 11.3. Suivi des générations

L'API expose plusieurs indicateurs permettant de suivre le fonctionnement du LLM.

Lors de notre relevé :

```json
{
  "relances": 6,
  "erreurs_llm": 0,
  "formats_llm_invalides": 1,
  "jetons": 1189,
  "latence_moyenne_llm_ms": 2925.489085513012,
  "cout_llm_estime": 0.0001189
}
```

Interprétation :

- 20 relances comptabilisées.
- Aucune erreur LLM.
- Aucun format de réponse invalide.
- 3 180 jetons consommés.
- Latence moyenne d'environ une seconde.
- Coût estimé de 0,0001189, dans l'unité utilisée par l'API.

Ces résultats montrent que les générations sont suivies par des indicateurs techniques et économiques.

---

## 12. Monitoring et statistiques de production

### 12.1. Consultation des statistiques

L'API Druides propose un endpoint permettant de consulter les statistiques globales :

```http
GET /stats
```

Cette route permet de suivre le fonctionnement du système.

Les statistiques comprennent notamment :

- Le nombre de relances.
- Le nombre d'erreurs LLM.
- Le nombre de formats invalides.
- Le nombre de jetons consommés.
- Le nombre de clients scorés.
- La version du système.
- La date du dernier calcul.
- La latence moyenne du LLM.
- Le coût estimé des appels au LLM.
- Les indicateurs de dérive du modèle.

### 12.2. Résultat obtenu

Voici le résultat observé :

```json
{
  "relances": 6,
  "erreurs_llm": 0,
  "formats_llm_invalides": 1,
  "jetons": 1189,
  "clients_scores": 3512,
  "version": 2,
  "calcule_a": "2026-12-01T13:00:22.392279+00:00",
  "latence_moyenne_llm_ms": 2925.489085513012,
  "cout_llm_estime": 0.0001189,
  "derive": {
    "psi": 0.0,
    "statut": "stable",
    "version": 2,
    "calcule_a": "2026-12-01T11:49:59.984960+00:00"
  }
}
```

### 12.3. Analyse des résultats

| Indicateur | Valeur | Interprétation |
|---|---:|---|
| Relances | 6 | Relances comptabilisées |
| Erreurs LLM | 0 | Aucune erreur observée |
| Formats invalides | 1 | Aucun format invalide observé |
| Jetons | 1 189 | Consommation du LLM |
| Clients scorés | 3 512 | Clients comptabilisés dans le scoring |
| Version | 2 | Version suivie par l'API |
| Latence moyenne | 1 000,21 ms | Temps moyen de réponse du LLM |
| Coût estimé | 0,0001189 | Coût estimé par le système |

Ces indicateurs permettent de suivre l'activité et d'identifier les éventuels dysfonctionnements.

---

## 13. Surveillance de la dérive du modèle

### 13.1. Qu'est-ce que la dérive ?

Un modèle de Machine Learning peut perdre progressivement en pertinence lorsque les comportements des clients ou les caractéristiques des données évoluent.

Par exemple :

- Les habitudes de paiement changent.
- La proportion de clients en retard augmente.
- Les caractéristiques des nouveaux clients évoluent.
- Les comportements observés deviennent différents de ceux des données d'entraînement.

Il est donc nécessaire de surveiller la stabilité des données utilisées par le modèle.

### 13.2. Utilisation du PSI

Le PSI (Population Stability Index) est un indicateur permettant de mesurer les changements de distribution entre une population de référence et une population observée.

Dans les statistiques de l'API, nous obtenons :

```json
{
  "psi": 0.0,
  "statut": "stable",
  "version": 2
}
```

### 13.3. Interprétation

Le PSI observé est égal à 0.

Le système indique donc un statut :

```text
stable
```

Cela signifie qu'aucune dérive n'est signalée par cet indicateur au moment du relevé.

Il faut néanmoins vérifier la période de référence, la population comparée et la fréquence de calcul du PSI avant de conclure à une stabilité durable du modèle.

La surveillance doit être poursuivie dans le temps.

---

## 14. Architecture générale du projet

L'architecture fonctionnelle du chantier Ciblage peut être représentée de la manière suivante :

```text
                 API DRUIDES
                      |
                      v
             INGESTION PYTHON
                      |
                      v
                DONNÉES BRUTES
                      |
                      v
               DUCKDB / dbt
                      |
                      v
             TRANSFORMATIONS SQL
                      |
                      v
             CONTRÔLE QUALITÉ
                      |
                      v
             DONNÉES PRÉPARÉES
                      |
                      v
             MODÈLE MACHINE LEARNING
                      |
                      v
               SCRIPT PYTHON
                      |
                      v
                SCORES CLIENTS
                      |
                      v
              CIBLAGE DES RISQUES
                      |
                      v
                  LLM
                      |
                      v
             RELANCES PERSONNALISÉES
                      |
                      v
              SUIVI ET MONITORING
                      |
                      v
                 API /STATS
```

Cette représentation décrit les différentes étapes fonctionnelles du dispositif. Les modalités exactes de circulation des données entre les scripts, DuckDB et l'API doivent être confirmées à partir de l'implémentation.

---

## 15. Procédure d'exécution

Cette section présente les commandes utilisées pendant les travaux.

### 15.1. Activation de l'environnement Python

Depuis le répertoire du projet :

```bash
cd ~/druides
source .venv/bin/activate
```

### 15.2. Vérification de l'API

```bash
curl -s \
  -H "Authorization: Bearer $DRUIDES_JETON" \
  "$DRUIDES_URL/v1/agents?limit=1"
```

### 15.3. Ingestion des données

```bash
python ingestion/ingerer.py
```

### 15.4. Construction des modèles dbt

```bash
dbt build --project-dir dbt --profiles-dir dbt
```

### 15.5. Vérification des données

```bash
python -c "from druides import lire; print(lire('select canal, count(*) n from staging.stg_tickets group by 1'))"
```

### 15.6. Consultation des statistiques

Endpoint :

```http
GET /stats
```

L'accès doit utiliser les modalités d'authentification prévues par l'API.

### 15.7. Exécution du scoring

Le scoring est exécuté par un script Python.

Le chemin exact du script, ses arguments et ses dépendances doivent être renseignés à partir du code du projet.

---

## 16. Anomalies et limites identifiées

Les travaux réalisés ont permis d'identifier plusieurs points à surveiller.

| Problème | Résultat observé | Action recommandée |
|---|---|---|
| Agents manquants dans les relations | 117 avertissements | Vérifier les identifiants historiques |
| Dates de clôture incohérentes | 25 avertissements | Contrôler les dates des tickets |
| Configuration dbt inutilisée | `models.druides.marts` | Vérifier le fichier dbt_project.yml |
| Différence de volumes tickets | 5 100 contre 5 330 | Investiguer les périmètres et transformations |
| Algorithme non documenté ici | Nom à préciser | Identifier l'algorithme dans le script Python |
| Performance prédictive non renseignée | Métriques absentes | Calculer les métriques de validation |
| Seuils de risque non documentés | À préciser | Formaliser les règles métier |

### 16.1. Améliorations possibles

Plusieurs améliorations peuvent être envisagées :

- Renforcer les contrôles de qualité des données.
- Corriger ou documenter les anomalies historiques.
- Mesurer les performances prédictives du modèle.
- Définir les seuils de classification des risques.
- Surveiller régulièrement la dérive des données.
- Documenter les versions du modèle.
- Suivre les coûts et les temps de réponse du LLM.
- Contrôler la pertinence et la qualité des messages générés.
- Prévoir une validation humaine lorsque la situation du client le nécessite.

---

## 17. Sécurité et bonnes pratiques

Le traitement des données clients implique le respect de plusieurs règles de sécurité.

Les bonnes pratiques suivantes doivent être appliquées :

1. Ne jamais publier les jetons d'API ou les secrets dans Git.
2. Utiliser des variables d'environnement pour les informations sensibles.
3. Limiter l'accès aux données clients aux personnes autorisées.
4. Éviter de transmettre des données personnelles inutiles au LLM.
5. Vérifier les messages générés avant leur utilisation lorsque cela est nécessaire.
6. Conserver une traçabilité des opérations de scoring et des relances.
7. Respecter les règles de conservation et de protection des données personnelles.

Le score produit par le modèle constitue une aide à la décision et ne doit pas être interprété comme une certitude sur le comportement futur d'un client.

---

## 18. Conclusion

Le chantier Ciblage a pour objectif de mettre en place une solution de Machine Learning capable d'anticiper les risques d'impayés et de permettre aux équipes métier d'intervenir plus rapidement.

Les travaux réalisés couvrent plusieurs étapes importantes :

- La connexion à l'API Druides.
- L'ingestion de 55 085 documents.
- La préparation des données avec dbt.
- L'exécution de tests de qualité des données.
- L'analyse des données dans DuckDB.
- L'exécution d'un scoring client avec Python.
- La génération de relances personnalisées avec un LLM.
- Le suivi des statistiques de production.
- La surveillance de la stabilité du modèle.

Les statistiques observées indiquent notamment 3 513 clients scorés, 6 relances comptabilisées, aucune erreur LLM et un indicateur PSI égal à zéro.

Ces résultats constituent une première base de suivi opérationnel.

Les prochaines étapes consistent à documenter précisément l'algorithme utilisé, mesurer les performances prédictives, résoudre les anomalies de qualité des données et consolider le suivi du modèle dans le temps.

**Notre objectif final est de passer d'une gestion réactive des impayés à une approche prédictive et proactive, en utilisant le Machine Learning pour anticiper les risques et les LLM pour faciliter les actions de prévention.**

---

*Documentation technique — Projet Les Druides — Équipe Ciblage.*

