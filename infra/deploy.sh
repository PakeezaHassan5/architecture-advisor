#!/usr/bin/env bash
# Blue/green deploy on a single Docker host with automatic rollback.
# Usage: IMAGE=ghcr.io/owner/ai-architecture-advisor:<sha> ./infra/deploy.sh
set -euo pipefail
IMAGE="${IMAGE:?set IMAGE}"
STATE=/opt/advisor/active_slot
ACTIVE=$(cat "$STATE" 2>/dev/null || echo blue)
NEXT=$([ "$ACTIVE" = blue ] && echo green || echo blue)
PORT=$([ "$NEXT" = blue ] && echo 8001 || echo 8002)

echo "Deploying $IMAGE to $NEXT slot on port $PORT (active: $ACTIVE)"
docker pull "$IMAGE"
docker rm -f "advisor_$NEXT" 2>/dev/null || true
docker run -d --name "advisor_$NEXT" --restart unless-stopped -p "$PORT:8000" \
  -e DEPLOY_ENV=production -v advisor_data:/data "$IMAGE"

if python3 ci/smoke_test.py --url "http://127.0.0.1:$PORT" && \
   python3 ci/canary_analyzer.py --url "http://127.0.0.1:$PORT"; then
  sed -i "s/127.0.0.1:800[12]/127.0.0.1:$PORT/" /etc/nginx/conf.d/advisor.conf
  nginx -s reload
  echo "$NEXT" > "$STATE"
  docker stop "advisor_$ACTIVE" 2>/dev/null || true
  echo "Promoted $NEXT"
else
  echo "Canary or smoke test failed: rolling back, $ACTIVE keeps serving traffic"
  docker rm -f "advisor_$NEXT"
  exit 1
fi
