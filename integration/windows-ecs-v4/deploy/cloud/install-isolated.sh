#!/bin/sh
set -eu
cd /opt/bi-v4-cloud
tar -xzf app.tar.gz
cp registration.json deploy/cloud/registration.json
cd deploy/cloud
install -d -m 0700 secrets
if [ ! -f secrets/pg_password ]; then
    umask 077
    python3 -c 'import secrets; print(secrets.token_hex(32))' > secrets/pg_password
fi
docker compose config --quiet
docker compose build api
docker compose up -d postgres
for n in $(seq 1 60); do
    if docker compose exec -T postgres pg_isready -U postgres -d bi_v4_disposable >/dev/null 2>&1; then break; fi
    sleep 2
done
docker compose run --rm admin bootstrap
docker compose run --rm admin test
docker compose up -d api
docker compose ps
echo P2_DEPLOY_READY
