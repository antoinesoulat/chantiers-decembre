#!/usr/bin/env bash
# Construit l'image du service et (re)lance le conteneur. À relancer après chaque promotion de modèle.
#   ./lancer_service.sh            port 8000 par défaut
#   PORT=8001 ./lancer_service.sh
#   RUN_OPTS="--network host" ./lancer_service.sh    LLM local (Ollama) : le conteneur partage le réseau de la machine
set -euo pipefail
cd "$(dirname "$0")"
NOM="${NOM:-druides-service}"
PORT="${PORT:-8000}"
mkdir -p logs service/donnees service/modeles
docker build ${BUILD_OPTS:-} -q -t "$NOM" service > /dev/null
docker rm -f "$NOM" > /dev/null 2>&1 || true
# réseau de la machine : pas de redirection de port, le service écoute directement sur $PORT
if [[ "${RUN_OPTS:-}" == *"--network host"* ]]; then RESEAU="-e PORT=$PORT"; else RESEAU="-p 127.0.0.1:$PORT:8000"; fi   # 127.0.0.1 : joignable depuis le VPS seulement, pas depuis Internet
# Le conteneur de rédaction reçoit uniquement les réglages nécessaires au LLM.
docker run -d --name "$NOM" --restart unless-stopped \
  --env-file <(grep -E '^(LLM_BASE_URL|LLM_API_KEY|LLM_MODEL|PRIX_PAR_MILLION_JETONS)=' .env) $RESEAU ${RUN_OPTS:-} \
  -v "$PWD/service/modeles:/app/modeles:ro" \
  -v "$PWD/service/donnees:/app/donnees:ro" \
  -v "$PWD/logs:/app/logs" \
  "$NOM" > /dev/null
sleep 3
curl -fsS "localhost:$PORT/sante" && echo || { echo "le service ne répond pas : docker logs $NOM"; exit 1; }
