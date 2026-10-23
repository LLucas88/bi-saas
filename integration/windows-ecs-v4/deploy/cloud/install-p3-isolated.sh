#!/bin/sh
set -eu
cd /opt/bi-v4-p3-20261023
test "$(docker image inspect bi-v4-receiver:p2-20261023 --format '{{.Id}}')" = 'sha256:c73d2f49e09fcae46fa968e202ac895607312b48a47b9eb3378555eb291c159e'
RAW=/var/lib/docker/volumes/bi-v4-cloud-isolated_raw_data/_data
test "$(find "$RAW" -maxdepth 1 -name '*.xlsx' | wc -l)" -eq 1
V4_REAL_SAMPLE_PATH=$(find "$RAW" -maxdepth 1 -name '*.xlsx')
export V4_REAL_SAMPLE_PATH
docker compose -f compose.p3-test.yaml up --abort-on-container-exit --exit-code-from tests
docker build --network=none -f deploy/cloud/Dockerfile.worker -t bi-v4-worker:p3-20261023 .
cd /opt/bi-v4-cloud/deploy/cloud
umask 077
mkdir -p /opt/bi-v4-p3-20261023/backups
docker compose exec -T postgres pg_dump -U postgres -d bi_v4_disposable -Fc > /opt/bi-v4-p3-20261023/backups/pre-p3-$(date +%Y%m%d%H%M%S).dump
cp /opt/bi-v4-p3-20261023/deploy/cloud/compose.p3.yaml ./compose.p3.yaml
docker compose -f compose.yaml -f compose.p3.yaml run --rm p3admin bootstrap
docker compose -f compose.yaml -f compose.p3.yaml up -d --no-deps worker
echo P3_WORKER_STARTED
