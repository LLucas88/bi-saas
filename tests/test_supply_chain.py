"""Fail closed on untrusted image refs, incomplete scans and false provenance."""
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]


def gate():
    return runpy.run_path(str(ROOT / 'scripts/supply_chain.py'))


@pytest.mark.parametrize('ref', ['alpine:latest', 'ghcr.io/other/image@sha256:' + 'a'*64,
                               'ghcr.io/llucas88/bi-saas-runtime:latest'])
def test_reject_unapproved_or_mutable_image(ref):
    with pytest.raises(ValueError):
        gate()['validate_ref'](ref)


def test_accept_approved_digest():
    gate()['validate_ref']('ghcr.io/llucas88/bi-saas-runtime@sha256:' + 'a'*64)


@pytest.mark.parametrize('scan', [{}, {'Results': []}, {'Results': [{}]}])
def test_incomplete_scan_is_not_clean(scan):
    with pytest.raises(ValueError):
        gate()['scan_gate'](scan, 'sha256:' + 'b'*64)


def test_high_unfixed_and_wrong_image_block():
    scan = {'Metadata': {'ImageID': 'sha256:'+'b'*64}, 'Results': [
        {'Target': 'OS', 'Class': 'os-pkgs', 'Vulnerabilities': [
            {'VulnerabilityID': 'CVE-fixture', 'Severity': 'HIGH', 'FixedVersion': ''}]}]}
    assert gate()['scan_gate'](scan, scan['Metadata']['ImageID']) is False
    with pytest.raises(ValueError):
        gate()['scan_gate'](scan, 'sha256:'+'c'*64)
    scan['Results'][0]['Vulnerabilities'] = []
    assert gate()['scan_gate'](scan, scan['Metadata']['ImageID']) is True


def test_signer_identity_is_not_supplied_by_caller():
    module = gate()
    assert module['ISSUER'] == 'https://token.actions.githubusercontent.com'
    assert module['IDENTITY'].endswith('/.github/workflows/image-candidates.yml@refs/heads/codex/p6-ci-validation')


def test_negative_rollback_requires_specific_reason_and_unchanged_schema():
    fn = gate()['validate_negative']
    good = {'status': 'BLOCKED', 'reason': 'MIGRATION_NOT_READY',
            'schema_before': 'v3014', 'schema_after': 'v3014'}
    fn(1, good)
    for code, report in [(0, good), (1, {}), (1, {**good, 'reason': 'PROBE_FAILED'}),
                         (1, {**good, 'schema_after': 'v3013'})]:
        with pytest.raises(ValueError):
            fn(code, report)
