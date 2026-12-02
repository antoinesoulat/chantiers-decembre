# Ciblage — choix et justification

Le chantier estime le risque qu’une échéance reste impayée dans un horizon de
trois mois. L’équipe teste le classement et la rédaction de brouillons dans le
cadre du TP. Le traitement horaire actualise les scores et les brouillons locaux.

## Pratiques retenues

| Demande initiale | Choix mis en œuvre | Pourquoi |
|---|---|---|
| Utiliser tout ce que l’on sait du client | Les modèles éligibles utilisent l’historique de facturation et, selon l’essai, le nombre de tickets. Le texte des échanges et les aides sont exclus des variables. | La facturation est directement liée au risque étudié. Exploiter les confidences du client détournerait le contenu de sa demande d’assistance. Le comptage permet de tester l’apport des contacts sans analyser leur contenu. |
| Utiliser la commune et la situation du client pour cibler | La commune et le type de client sont testés dans un modèle expérimental qui reste hors de la promotion. Un export agrégé compare la répartition des communes entre le top 5 % et la population. | La commune peut refléter des écarts socio-économiques. Un gain de précision ne suffit pas à justifier son utilisation pour sélectionner des clients. La comparaison agrégée sert à repérer une surreprésentation, y compris avec un modèle qui exclut cette variable. |
| Personnaliser la relance à partir des difficultés confiées | OpenRouter reçoit une consigne générique, sans identité, score, facture ou extrait de ticket. Le modèle sélectionne deux formulations approuvées. Le service assemble le message et se replie sur une combinaison fixe en cas de réponse invalide. | Le fournisseur peut rédiger ce message sans données client. La confirmation d’un impayé exige une vérification de la facture. Le premier essai en texte libre a inventé un défaut de règlement et une conséquence possible sur le service. Le contrôle par liste empêche ce texte de se retrouver dans le brouillon. |
| Transmettre la liste au recouvrement dès jeudi | Le service écoute sur la boucle locale et les relances restent dans `sortie/relances.jsonl`. Une éventuelle prise de contact hors TP passerait par une décision humaine sur des éléments de facturation vérifiés. | Même parmi les 5 % les mieux classés, le modèle peut produire des faux positifs. Une relance automatique ferait supporter ces erreurs aux clients. |
| Construire les variables à partir des dossiers disponibles aujourd’hui | Les fenêtres s’arrêtent avant la date de référence, et les dates de paiement observées après cette date servent uniquement à déterminer l’état à cette date ou la cible future. La validation se fait sur une cohorte plus récente que l’apprentissage. | Une variable renseignée après la date de référence peut gonfler les résultats. Au moins trois mois séparent le début de la dernière fenêtre d’apprentissage de la validation pour que ses résultats soient déjà observables. L’échantillon et les paiements ingérés associent une date de paiement aux factures payées ou régularisées. Le montant et l’émission viennent du dernier document reçu. Les corrections rétroactives éventuelles restent une limite des cohortes reconstituées. |

Les choix de données s’appuient sur les principes de limitation des finalités et
de minimisation de l’article 5, paragraphe 1, points b et c du RGPD.
L’ingestion du kit conserve les documents bruts dans DuckDB. Avant tout usage
avec des données personnelles réelles, la collecte locale devrait se limiter
aux champs nécessaires, avec des accès et une durée de conservation définis.
[Article 5 du RGPD — CNIL](https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre2)

Consigner dans [le registre des manquements](registre.md) les faits effectivement
observés pendant le TP avec leur emplacement dans le code ou la chaîne.

Sur les 37 081 factures importées, 1 496 dépassent 5 €/kWh. Leur prix
médian est de 24,02 €/kWh contre 0,26 €/kWh pour le reste. Pour que ces
valeurs ne dominent pas le score, leur montant est écarté de la somme des
échéances. L’existence de la facture et le retard continuent d’être comptés.
Le montant du chèque énergie sert à un audit agrégé du classement. Un
montant positif indique une utilisation observée dans l’historique, et
cette mesure peut manquer les bénéficiaires ayant utilisé leur aide ailleurs.

Le modèle exploratoire utilise le référentiel client disponible au moment de
l’extraction. L’historique des communes et types de clients serait nécessaire
pour reproduire exactement la situation à chaque date. Le conteneur de
rédaction reçoit les réglages OpenRouter par le script de lancement. Le jeton
Druides est réservé à l’ingestion.

## Résultats sur les données du TP

L’ingestion a importé 5 157 tickets, 3 513 clients et 37 081 paiements.
Le build dbt ciblé compte 26 étapes réussies, deux avertissements et zéro
erreur. Les avertissements concernent 1 496 montants atypiques et 25 tickets
clôturés avant leur date de création. Le score utilise la date de création
pour compter les tickets et ignore la date de clôture.

La cohorte de validation du 1er septembre 2026 contient 3 472 clients avec
une cible observable et 141 impayés, soit 4,06 %. Les trois essais classent
les mêmes clients.

| Essai MLflow | Précision sur les 174 premiers | Statut |
|---|---:|---|
| Facturation | 16,09 % (28 impayés) | Comparé |
| Facturation et comptage des tickets | 18,97 % (33 impayés) | Champion, version 2 |
| Facturation, comptage des tickets, commune et type | 17,82 % (31 impayés) | Exploratoire |

Le champion a scoré 3 512 clients et en a classé 176 dans le top 5 %. Un
montant de chèque énergie positif apparaît dans l’historique de 82 clients
du top 5 % (46,59 %) et de 457 clients de la population scorée (13,01 %).
Brest représente 10,80 % du top 5 % et 8,71 % de la population. Saint-Brieuc
représente 1,14 % du top 5 % et 3,45 % de la population. L’audit montre que
l’exclusion directe de la commune et du chèque énergie laisse subsister
des écarts de représentation. Il ne permet pas d’en attribuer la cause à
une variable. La précision observée signifie aussi que 141 des 174 clients
les mieux classés à la validation n’avaient pas d’impayé selon notre cible.
Ces résultats motivent la vérification humaine avant toute action.

Les commandes figurent dans le [README d’exploitation](README.md#exploitation-du-chantier-ciblage).

## Relecture des 20 brouillons

Le premier essai en texte libre avait fabriqué une absence de règlement et
évoqué une interruption de service. Après ce constat, le service a limité le
contenu aux phrases approuvées. Le test suivant a aussi montré que le modèle
entourait spontanément sa réponse de balises Markdown. La demande explicite
d’un objet JSON a permis de lire ses choix tout en gardant une formulation de
repli pour les réponses invalides.

La version finale a généré 20 brouillons pour 20 clients distincts, avec
20 réponses JSON valides et zéro erreur LLM. La relecture a vérifié que chaque
brouillon décrit une action claire, garde un ton neutre et évite les montants,
dates, menaces et affirmations de dette.

| Brouillons relus | Commentaire |
|---|---|
| 1 à 9, 11 à 17, 19 et 20 | La rubrique Facturation donne une consigne précise. L’offre d’aide reste neutre et la formulation est identique sur ces 18 brouillons. |
| 10 | L’invitation à retrouver les informations de facturation est claire. Elle est un peu moins précise sur l’emplacement à consulter. |
| 18 | La rubrique à consulter est explicite et la seconde phrase propose un accompagnement sans présumer une difficulté. |

`/stats` indique 3 880 jetons et un coût estimé de 0,000388 USD pour ces
20 brouillons selon le tarif moyen de la configuration. Les deux passages
manuels successifs donnent un PSI de 0,0 pour la version 2. Le test confirme
la stabilité entre ces deux passages. Une observation sur plusieurs heures
reste nécessaire après l’activation du cron sur le VPS cible.
