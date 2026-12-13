#!/usr/bin/env python3
"""Import the reviewed public RUD consolidated workbook for the three pilot cities."""
import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import re
from types import SimpleNamespace
from openpyxl import load_workbook
from ingest_rud_history import PILOTS, norm

ROOT = Path(__file__).resolve().parents[2]
FIELDS = {
    'familias': ('registered_families', 'families'),
    'personas': ('registered_people', 'people'),
    'viviendas_destruidas': ('destroyed_dwellings', 'dwellings'),
    'viviendas_averiadas': ('damaged_dwellings', 'dwellings'),
    'viviendas_habitables': ('habitable_dwellings', 'dwellings'),
    'viviendas_no_habitables': ('uninhabitable_dwellings', 'dwellings'),
}
URL = 'https://rud.gestiondelriesgo.gov.co/'

def prepare(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    book = load_workbook(path, read_only=True, data_only=True)
    rows, seen = [], set()
    try:
        sheet = book['Reporte RUD']
        iterator = sheet.values
        title = str(next(iterator)[0])
        match = re.search(r'Fecha\s+de\s+reporte\s*:\s*(\d{2}/\d{2}/\d{4}),\s*(\d{1,2}:\d{2}:\d{2}\s*[AP]M)', title, re.I)
        if not match:
            raise ValueError('Report timestamp not recognized; inspect original title')
        # The observed report date 12/12 is unambiguous; event dates are Colombian dd/mm/yyyy.
        report = datetime.strptime(' '.join(match.groups()).upper(), '%d/%m/%Y %I:%M:%S %p')
        if report.date().isoformat() != '2026-12-12':
            raise ValueError('This importer was reviewed for the 2026-12-12 report only')
        headers = [str(v).strip() for v in next(iterator)]
        required = {'departamento','municipio','fecha_evento','evento', *FIELDS}
        if not required.issubset(headers) or len(set(headers)) != len(headers):
            raise ValueError('Unexpected headers')
        for values in iterator:
            rec = dict(zip(headers, values))
            code = PILOTS.get((norm(str(rec.get('departamento',''))), norm(str(rec.get('municipio','')))))
            if not code:
                continue
            if norm(str(rec['evento'])) != 'sismo' or str(rec['fecha_evento']).strip() != '10/08/2026':
                continue
            if code in seen:
                raise ValueError(f'Duplicate municipality/event: {code}')
            seen.add(code)
            for field,(metric,unit) in FIELDS.items():
                text = str(rec.get(field)).strip()
                if not re.fullmatch(r'[0-9]+', text):
                    raise ValueError(f'Unexpected count: {code} {field}; review workbook')
                value = int(text)
                rows.append(dict(source='RUD_CONSOLIDATED', territory_code=code,
                    territory_level='municipality', domain='disaster_registration', period=report.date().isoformat(),
                    metric=metric, group_key='all', value=value, unit=unit,
                    evidence_type='official_aggregate', sample_cases=None, share=None, share_margin_min=None,
                    source_url=URL, source_as_of=report.isoformat(),
                    notes=f'Public consolidated RUD report; event 2026-08-10; source field={field}; report local time as printed; file SHA256={digest}; cumulative registration count, not recovery.'))
        if seen != set(PILOTS.values()):
            raise ValueError(f'Missing pilot municipalities: {set(PILOTS.values())-seen}')
        return rows
    finally:
        book.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file', type=Path, default=ROOT/'data/raw/rud/reporte-consolidado-rud.xlsx')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    rows = prepare(args.file)
    for r in rows:
        print(r['territory_code'], r['period'], r['metric'], r['value'])
    print(f'Prepared {len(rows)} metric records')
    if args.apply:
        from ingest import load, METRIC_DDL
        load(SimpleNamespace(database='territorial_recovery'), [('source_metrics_v1', METRIC_DDL, rows)])
    else:
        print('Dry run: no database writes.')

if __name__ == '__main__':
    main()
