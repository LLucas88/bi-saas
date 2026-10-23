#!/bin/sh
set -eu
cd /opt/bi-v4-cloud
docker load -i receiver-image.tar.gz
cd deploy/cloud
# Initial slow build was cancelled before DB creation. Rotate its unused password.
if ! docker volume inspect bi-v4-cloud-isolated_pg_data >/dev/null 2>&1; then
    umask 077
    python3 -c 'import secrets; print(secrets.token_hex(32))' > secrets/pg_password
fi
docker run --rm --entrypoint python bi-v4-receiver:p2-20261023 -c "from pathlib import Path; assert not Path('/app/deploy/cloud/secrets').exists(); print('IMAGE_SECRET_EXCLUSION_PASS')"
docker compose config --quiet
docker compose up -d postgres
for n in $(seq 1 60); do
    if docker compose exec -T postgres pg_isready -U postgres -d bi_v4_disposable >/dev/null 2>&1; then break; fi
    sleep 2
done
docker compose run --rm admin bootstrap
docker compose run --rm admin test
docker compose up -d --no-build api
docker compose ps
echo P2_DEPLOY_READY
