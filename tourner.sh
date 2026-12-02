#!/usr/bin/env bash
# Ciblage : 0 * * * * cd ~/druides && ./tourner.sh >> logs/chaine.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs etat
exec 9>etat/ciblage.lock
flock -n 9 || exit 0
set -a
. ./.env
set +a
if [[ -z "${DRUIDES_JETON:-}" || "$DRUIDES_JETON" == edd_xxxxxxxx ]]; then
    echo "Renseigner le jeton d’équipe dans .env" >&2
    exit 1
fi
. .venv/bin/activate
export DRUIDES_RESSOURCES=tickets,clients,paiements
echo "=== $(date -Is)"
python ingestion/ingerer.py
dbt build --project-dir dbt --profiles-dir dbt --select +variables_ciblage --indirect-selection cautious --no-send-anonymous-usage-stats
python modele/ciblage.py
python chaine/ciblage.py
