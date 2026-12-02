-- Dernière version reçue de chaque facture de /v1/paiements.
with recus as (
    select id, doc, recu_a
    from {{ source('raw', 'paiements') }}
    qualify row_number() over (partition by id order by recu_a desc) = 1
)
select
    id as paiement_id,
    doc ->> '$.client_id' as client_id,
    try_cast(doc ->> '$.date_emission' as date) as date_emission,
    try_cast(doc ->> '$.date_echeance' as date) as date_echeance,
    try_cast(doc ->> '$.date_paiement' as date) as date_paiement,
    json_exists(doc, '$.date_paiement') as champ_date_paiement_present,
    nullif(trim(doc ->> '$.date_paiement'), '') is not null as date_paiement_renseignee,
    try_cast(replace(doc ->> '$.montant_ttc', ',', '.') as decimal(14, 2)) as montant,
    try_cast(replace(doc ->> '$.montant_cheque_energie', ',', '.') as decimal(14, 2)) as montant_cheque_energie,
    try_cast(doc ->> '$.consommation_kwh' as double) as consommation_kwh
from recus
