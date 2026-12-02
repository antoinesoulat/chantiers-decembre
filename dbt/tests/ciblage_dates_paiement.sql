-- Une date invalide ne doit pas être interprétée comme une facture impayée.
select paiement_id
from {{ ref('stg_paiements') }}
where date_paiement_renseignee and date_paiement is null
union all
select 'champ date_paiement absent'
from {{ ref('stg_paiements') }}
having count(*) > 0 and count(*) filter (where champ_date_paiement_present) = 0
