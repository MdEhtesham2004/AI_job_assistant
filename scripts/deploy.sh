#!/usr/bin/env bash
# Production deploy on the VM. Run by GitHub Actions over SSH (the deploy key's forced command
# runs `git pull` first, then this script), or by hand: cd ~/AI_job_assistant && bash scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

DC=(docker compose -f docker-compose.prod.yml -f docker-compose.https.yml --env-file .env.prod)

echo "== deploying $(git log -1 --format='%h %s')"
# Builds changed images (cache keeps it short), runs migrate, recreates what changed.
"${DC[@]}" up -d --build --remove-orphans

echo "== waiting for the api to be healthy"
for _ in $(seq 1 36); do
  status=$(docker inspect -f '{{.State.Health.Status}}' findmyjobs-api 2>/dev/null || echo missing)
  [ "$status" = healthy ] && break
  sleep 5
done
if [ "$status" != healthy ]; then
  echo "!! api is '$status' after 3 minutes"; "${DC[@]}" logs --tail 60 api migrate; exit 1
fi

# The full path a browser takes: nginx (TLS) -> api.
docker exec findmyjobs-web wget -q -O /dev/null --no-check-certificate https://127.0.0.1/api/v1/health \
  || { echo "!! nginx -> api check failed"; "${DC[@]}" logs --tail 30 web; exit 1; }

# Old images left untagged by the rebuild; the label limits this to this project's own images.
docker image prune -f --filter label=com.docker.compose.project=ai-job-platform-prod >/dev/null

"${DC[@]}" ps --format 'table {{.Name}}\t{{.Status}}'
echo "== deploy OK"
