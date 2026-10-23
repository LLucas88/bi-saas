"""Local disposable exporter -> Prometheus scrape smoke. No cloud or published ports."""
import argparse
import inspect
from pathlib import Path
import subprocess
import tempfile
from uuid import uuid4


def check_live():
    import time
    import httpx
    with httpx.Client(timeout=5, trust_env=False) as client:
        for _ in range(60):
            try:
                data = client.get('http://prometheus:9090/api/v1/query',
                                  params={'query': 'bi_monitor_source_up{job="bi-operations"}'}).json()
                results = data['data']['result']
                if {r['metric']['source']: r['value'][1] for r in results} == {
                    'postgresql': '1', 'redis': '1', 'backup': '1'
                }:
                    break
            except (httpx.HTTPError, ValueError, KeyError):
                pass
            time.sleep(.5)
        else:
            raise AssertionError('Real Prometheus did not collect all three healthy sources')
        assert client.get('http://operations-monitor:8000/internal/metrics').status_code == 401
        result = client.get('http://prometheus:9090/api/v1/query', params={
            'query': 'bi_backup_drill_status{state="verified"}'}).json()['data']['result']
        assert len(result) == 1 and result[0]['value'][1] == '1'
        print('PASS: live authenticated Prometheus scrape, PG/Redis/backup up=1, verified drill=1, unauthenticated=401')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-image', required=True)
    parser.add_argument('--evidence-dir', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    evidence = Path(args.evidence_dir).resolve()
    if not (evidence / 'backup.json').is_file():
        raise ValueError('Run the actual backup drill first')
    prefix = 'bi-p6-monitor-live-' + uuid4().hex[:10]
    containers = []

    def docker(*command):
        return subprocess.check_output(['docker', *command], text=True, timeout=60).strip()

    with tempfile.TemporaryDirectory(prefix='p6-monitor-', dir=root / '.local') as temporary:
        temp = Path(temporary)
        (temp / 'token').write_text('synthetic-live-scrape-only', encoding='utf-8')
        config = (root / 'infra/monitoring/prometheus.operations.yaml').read_text(encoding='utf-8')
        config = config.replace('scrape_interval: 30s', 'scrape_interval: 2s')
        config = config.replace('scrape_timeout: 15s', 'scrape_timeout: 2s')
        (temp / 'prometheus.yaml').write_text(config, encoding='utf-8')
        try:
            name = prefix + '-exporter'
            containers.append(name)
            docker('run', '-d', '--pull=never', '--name', name,
                   '--network', 'bi-p6-monitor_default', '--network-alias', 'operations-monitor',
                   '--read-only', '--cap-drop=ALL', '-e',
                   'DATABASE_URL=postgresql://bi_monitor_login:monitor-test-only@postgres/bi_v3_test',
                   '-e', 'REDIS_URL=redis://redis:6379/5', '-e', 'METRICS_TOKEN=synthetic-live-scrape-only',
                   '-v', f'{evidence}:/run/bi-backup:ro',
                   '-v', f'{root / "core"}:/workspace/core:ro', args.python_image,
                   'uvicorn', 'main:app', '--app-dir', 'apps/operations-monitor', '--host', '0.0.0.0',
                   '--port', '8000', '--no-access-log')
            name = prefix + '-prometheus'
            containers.append(name)
            docker('run', '-d', '--name', name, '--network', 'bi-p6-monitor_default',
                   '--network-alias', 'prometheus', '--read-only', '--cap-drop=ALL',
                   '--tmpfs', '/prometheus:mode=1777',
                   '-v', f'{temp / "prometheus.yaml"}:/etc/prometheus/prometheus.yml:ro',
                   '-v', f'{temp / "token"}:/run/secrets/bi_operations_metrics_token:ro',
                   '-v', f'{root / "infra/monitoring"}:/etc/prometheus/bi:ro',
                   'prom/prometheus@sha256:29c1e0b48ad816750245dea3d65ac3ce57dda30547e67b1e9a5176e2953cc4dc')
            name = prefix + '-client'
            containers.append(name)
            print(docker('run', '--rm', '--pull=never', '--name', name,
                         '--network', 'bi-p6-monitor_default', args.python_image,
                         'python', '-c', inspect.getsource(check_live) + '\ncheck_live()'))
        finally:
            for name in reversed(containers):
                subprocess.run(['docker', 'rm', '-f', '-v', name], capture_output=True, timeout=30)


if __name__ == '__main__':
    main()
