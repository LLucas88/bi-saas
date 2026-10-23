#!/bin/sh
set -eu
cd /opt/bi-v4-p4-20261023
test "$(docker image inspect bi-v4-receiver:p2-20261023 --format '{{.Id}}')" = 'sha256:c73d2f49e09fcae46fa968e202ac895607312b48a47b9eb3378555eb291c159e'
V4_REAL_SAMPLE_PATH=$(find /var/lib/docker/volumes/bi-v4-cloud-isolated_raw_data/_data -maxdepth 1 -name '*.xlsx')
export V4_REAL_SAMPLE_PATH
docker compose -p bi-v4-p4-tests -f compose.p3-test.yaml -f compose.p4-test.yaml up --abort-on-container-exit --exit-code-from tests
docker build --network=none -f deploy/cloud/Dockerfile.metrics -t bi-v4-metrics:p4-20261023 .
cd /opt/bi-v4-cloud/deploy/cloud
umask 077
mkdir -p /opt/bi-v4-p4-20261023/backups
docker compose exec -T postgres pg_dump -U postgres -d bi_v4_disposable -Fc > /opt/bi-v4-p4-20261023/backups/pre-p4-$(date +%Y%m%d%H%M%S).dump
cp /opt/bi-v4-p4-20261023/deploy/cloud/compose.p4.yaml ./compose.p4.yaml
docker compose -f compose.yaml -f compose.p3.yaml -f compose.p4.yaml run --rm p4admin bootstrap
docker compose -f compose.yaml -f compose.p3.yaml -f compose.p4.yaml up -d --no-deps metrics
cp /opt/bi-v4-ip-edge/Caddyfile /opt/bi-v4-p4-20261023/backups/Caddyfile.pre-p4
cp /opt/bi-v4-p4-20261023/deploy/ip-edge/Caddyfile /opt/bi-v4-ip-edge/Caddyfile
cd /opt/bi-v4-ip-edge
if docker compose exec -T edge caddy validate --config /etc/caddy/Caddyfile; then
  docker compose restart edge
else
  cp /opt/bi-v4-p4-20261023/backups/Caddyfile.pre-p4 /opt/bi-v4-ip-edge/Caddyfile
  exit 1
fi
echo P4_ISOLATED_STARTED
