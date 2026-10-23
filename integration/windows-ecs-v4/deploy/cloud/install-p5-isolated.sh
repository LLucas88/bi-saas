#!/bin/sh
set -eu
cd /opt/bi-v4-p5-20261023
export V4_REAL_SAMPLE_PATH=$(find /var/lib/docker/volumes/bi-v4-cloud-isolated_raw_data/_data -maxdepth 1 -name '*.xlsx')
docker compose -p bi-v4-p5-tests -f compose.p3-test.yaml -f compose.p4-test.yaml up --abort-on-container-exit --exit-code-from tests
docker run --rm --network none -v /opt/bi-v4-p5-20261023:/app:ro -w /app --entrypoint python bi-v4-receiver:p2-20261023 -m pytest tests/test_ops.py -q --tb=short -p no:cacheprovider
docker build --network none -f deploy/cloud/Dockerfile.worker -t bi-v4-worker:p5-20261023 .
umask 077
mkdir -p /opt/bi-v4-ops
chmod 700 /opt/bi-v4-ops
cp ops_monitor.py ops_backup.py ops_gate.py /opt/bi-v4-ops/
cp deploy/cloud/compose.p5.yaml /opt/bi-v4-cloud/deploy/cloud/
cd /opt/bi-v4-cloud/deploy/cloud
docker compose -f compose.yaml -f compose.p3.yaml -f compose.p4.yaml -f compose.p5.yaml up -d --no-deps worker
cp /opt/bi-v4-p5-20261023/deploy/cloud/bi-v4-monitor.service /opt/bi-v4-p5-20261023/deploy/cloud/bi-v4-monitor.timer /opt/bi-v4-p5-20261023/deploy/cloud/bi-v4-backup.service /opt/bi-v4-p5-20261023/deploy/cloud/bi-v4-backup.timer /etc/systemd/system/
systemctl daemon-reload
systemctl start bi-v4-backup.service
systemctl start bi-v4-monitor.service
systemctl enable --now bi-v4-monitor.timer bi-v4-backup.timer
echo P5_ISOLATED_INSTALLED
