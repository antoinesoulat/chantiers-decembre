with bornes as (
    select date_trunc('month', min(date_echeance)) + interval '6 months' as debut,
           least(max(date_echeance), current_date) as fin
    from {{ ref('stg_paiements') }}
)
select jour::date as date_reference, false as est_scoring
from bornes, lateral generate_series(debut, fin - interval '3 months', interval '1 month') as dates(jour)
union all
select current_date, true
