with population as (
    select c.client_id, c.commune_cle, c.type_client, d.date_reference, d.est_scoring
    from {{ ref('stg_clients') }} c
    cross join {{ ref('dates_reference_ciblage') }} d
    where not c.est_test and (d.est_scoring or c.date_souscription < d.date_reference)
),
paiements as (
    select p.client_id, p.date_reference,
           count(f.paiement_id) as nb_echeances,
           -- Garder l'échéance, sans laisser un prix au kWh aberrant piloter le score.
           coalesce(sum(f.montant) filter (
               where f.consommation_kwh > 0 and f.montant / f.consommation_kwh <= 5
           ), 0) as montant_echu,
           count(*) filter (where f.paiement_id is not null and
              (f.date_paiement is null or f.date_paiement >= p.date_reference)) as nb_non_reglees,
           count(*) filter (where f.date_paiement > f.date_echeance and
              f.date_paiement < p.date_reference) as nb_reglees_en_retard
    from population p
    left join {{ ref('stg_paiements') }} f on f.client_id = p.client_id
        and f.date_emission < p.date_reference
        and f.montant > 0
        and f.date_echeance >= p.date_reference - interval '6 months'
        and f.date_echeance < p.date_reference
    group by p.client_id, p.date_reference
),
tickets as (
    select p.client_id, p.date_reference, count(t.ticket_id) as nb_tickets
    from population p
    left join {{ ref('stg_tickets') }} t on t.client_id = p.client_id
        and t.date_creation_utc >= p.date_reference - interval '6 months'
        and t.date_creation_utc < p.date_reference
    group by p.client_id, p.date_reference
),
cibles as (
    select p.client_id, p.date_reference,
           max(case when f.date_paiement is null or f.date_paiement >= p.date_reference + interval '3 months' then 1 else 0 end) as impaye
    from population p
    join {{ ref('stg_paiements') }} f on f.client_id = p.client_id
        and f.date_echeance >= p.date_reference
        and f.date_echeance < p.date_reference + interval '3 months'
        and f.montant > 0
    where not p.est_scoring
    group by p.client_id, p.date_reference
)
select p.*, f.nb_echeances, f.montant_echu, f.nb_non_reglees, f.nb_reglees_en_retard,
       t.nb_tickets, c.impaye
from population p
join paiements f using (client_id, date_reference)
join tickets t using (client_id, date_reference)
left join cibles c using (client_id, date_reference)
