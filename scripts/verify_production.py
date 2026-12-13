#!/usr/bin/env python3
"""Transparentes: bounded read-only production acceptance checks (stdlib only)."""
import argparse
import json
import os
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = 'https://transparentes-api-839598043152.us-east1.run.app'
ZONE = '6600110000000011510341'
EXPECTED = {'census_block': 4787, 'barrio': 486}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url', default=BASE)
    p.add_argument('--report', default='production-verification.json')
    args = p.parse_args()
    base = args.url.rstrip('/')
    if not base.startswith('https://'):
        p.error('Use an HTTPS Cloud Run URL')
    token = subprocess.check_output(['gcloud', 'auth', 'print-identity-token'], text=True).strip()
    results = []
    snapshots = {}

    def check(name, path, validator, expected=(200,), auth=True):
        start = time.monotonic()
        status, body, error = None, None, None
        try:
            headers = {'Accept': 'application/json'}
            if auth:
                headers['Authorization'] = 'Bearer ' + token
            req = Request(base + path, headers=headers)
            try:
                with urlopen(req, timeout=95) as response:
                    status = response.status
                    raw = response.read(8 * 1024 * 1024 + 1)
            except HTTPError as exc:
                status = exc.code
                raw = exc.read(4096)
            if status not in expected:
                raise ValueError(f'expected HTTP {expected}, received {status}')
            if validator is not None:
                body = json.loads(raw)
                validator(body)
        except (ValueError, TypeError, KeyError, AssertionError, IndexError, OSError, URLError) as exc:
            error = str(exc)[:300] or type(exc).__name__
        elapsed = round(time.monotonic() - start, 3)
        results.append({'test': name, 'http': status, 'seconds': elapsed, 'pass': error is None, 'error': error})
        print(f"{'PASS' if error is None else 'FAIL'} {name}: HTTP {status} ({elapsed}s)" + (f' — {error}' if error else ''), flush=True)
        return body if error is None else None

    def status_ok(x):
        assert x['status'] == 'ok', 'status is not ok'

    def territories(x):
        assert any(t['municipality_code'] == '66001' for t in x), 'Pereira absent'

    def layers(x):
        assert x['municipality_code'] == '66001'
        for layer, count in EXPECTED.items():
            matches = [a for a in x['geographic_layers'] if a['layer'] == layer]
            assert len(matches) == 1, f'{layer}: expected one current snapshot, inspect layer catalog'
            assert int(matches[0]['records']) == count, f'{layer}: count differs from verified baseline'
            snapshots[layer] = matches[0]['snapshot_id']

    def fc_validator(layer, count, page_size, offset=0):
        def validate(x):
            assert x['type'] == 'FeatureCollection'
            assert x['snapshot_id'] == snapshots[layer]
            assert x['total_matching'] == count
            assert len(x['features']) == page_size
            assert x['next_offset'] == (offset+page_size if offset+page_size < count else None)
            for f in x['features']:
                assert f['type'] == 'Feature' and f['geometry']['type'] in ('Polygon','MultiPolygon')
                assert f['properties']['zone_id'] == f['id']
                assert f['properties']['layer'] == layer
        return validate

    def metrics(x):
        assert x['zone_id'] == ZONE
        assert str(x['reference_period']).startswith('2018')
        vals = {m['metric']: m for m in x['metrics']}
        assert float(vals['population']['value']) == 824, 'population differs from reference'
        assert float(vals['mixed_use_units']['value']) == 1
        v = vals['dwelling_internet_exclusion']
        assert float(v['numerator']) == 55 and float(v['denominator']) == 260
        assert abs(float(v['value']) - 21.15) < 0.02

    check('anonymous denied', '/health/live', None, (401,403), auth=False)
    if check('container liveness', '/health/live', status_ok) is None:
        print('Stop: verify IAM/URL before contacting database.')
    elif check('database connectivity', '/health', status_ok) is None:
        print('Stop: check runtime secret, SQL credentials, network and Cloud Run logs.')
    else:
        check('territories', '/api/v1/territories', territories)
        catalog = check('layer catalog and counts', '/api/v1/layers', layers)
        if catalog is not None:
            for layer, count in EXPECTED.items():
                query = {'municipality':'66001','layer':layer,'snapshot_id':snapshots[layer],'limit':2}
                first = check(f'{layer} first page', '/api/v1/map/features?'+urlencode(query), fc_validator(layer,count,2))
                if first is not None and layer == 'census_block':
                    query['offset'] = 2
                    def second(x):
                        fc_validator(layer,count,2,2)(x)
                        assert not ({f['id'] for f in x['features']} & {f['id'] for f in first['features']}), 'overlapping pages'
                    check('census_block next page', '/api/v1/map/features?'+urlencode(query), second)
            check('known census block metrics', f'/api/v1/zones/{ZONE}/metrics?'+urlencode({'snapshot_id':snapshots['census_block']}), metrics)
            check('invalid bbox rejected', '/api/v1/map/features?bbox=1,2,0,3&limit=1', None, (422,))
            check('unsupported city rejected', '/api/v1/layers?municipality=76001', None, (404,))
    report = {'url':base,'tested_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'results':results,'snapshots':snapshots}
    with open(args.report,'w',encoding='utf-8') as f:
        json.dump(report,f,indent=2)
    print(f"{sum(r['pass'] for r in results)}/{len(results)} checks passed. Report: {args.report}")
    return 0 if len(results)==11 and all(r['pass'] for r in results) else 1

if __name__ == '__main__':
    sys.exit(main())
