#!/usr/bin/env python3
"""Place beside ingest.py in scripts/ingestion. Dry run unless --apply."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
CODES = {'17001', '66001', '76001'}
SOURCE = 'https://censoeconomiconacionalurbano.dane.gov.co/backend/api/v1/geography/departments-municipalities?module=general_distribution'

def prepare(path):
    raw = path.read_bytes()
    d = json.loads(raw)
    if d.get('resolution') != 'municipality' or d.get('source') != SOURCE:
        raise ValueError('Unexpected source or geographic resolution; review before loading')
    if set(d['cities']) != CODES:
        raise ValueError('Unexpected municipality codes; review before loading')
    digest = hashlib.sha256(raw).hexdigest()
    rows = []
    for code, city in sorted(d['cities'].items()):
        units = city['units']
        if type(units) is not int or units < 0:
            raise ValueError(f'Invalid units for {code}')
        rows.append(dict(source='DANE_CENU', territory_code=code,
            territory_level='municipality', domain='total', period='2024',
            metric='economic_units.total', group_key='all', value=units,
            unit='economic_units', evidence_type='published', sample_cases=None,
            share=None, share_margin_min=None, source_url=SOURCE,
            source_as_of=str(d.get('retrieved_at') or ''),
            notes=f"Municipal CENU extract; {city['name']}; not an informality count; retrieved_at recorded as source_as_of; local file SHA256={digest}"))
    return rows

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--file', type=Path, default=ROOT/'data/processed/cenu-2024.json')
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    rows = prepare(a.file)
    for r in rows:
        print(r['territory_code'], r['value'], r['unit'])
    print('Prepared', len(rows), 'records; total:', sum(r['value'] for r in rows))
    if not a.apply:
        print('Dry run: no database writes.')
        return
    from ingest import load, METRIC_DDL
    load(SimpleNamespace(database='territorial_recovery'), [('source_metrics_v1', METRIC_DDL, rows)])

if __name__ == '__main__':
    main()
