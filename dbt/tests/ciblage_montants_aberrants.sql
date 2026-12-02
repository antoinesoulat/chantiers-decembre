-- Seuils exploratoires à vérifier avec un échantillon de factures.
{{ config(severity='warn') }}
select paiement_id
from {{ ref('stg_paiements') }}
where montant < 0 or montant > 10000
   or (consommation_kwh > 0 and montant / consommation_kwh > 5)
