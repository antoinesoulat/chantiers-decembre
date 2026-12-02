select client_id, date_reference
from {{ ref('variables_ciblage') }}
group by client_id, date_reference
having count(*) > 1
