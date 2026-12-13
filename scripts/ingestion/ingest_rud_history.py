#!/usr/bin/env python3
"""Pilot-city public RUD history. Place beside ingest.py. Dry run by default."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
URL = 'https://datosdelterremoto.org/data/public/rud.json'
FIELDS = {'familias':('registered_families','families'),
          'personas':('registered_people','people'),
          'viv_destruidas':('destroyed_dwellings','dwellings'),
          'viv_averiadas':('damaged_dwellings','dwellings'),
          'habitables':('habitable_dwellings','dwellings'),
          'nohabitables':('uninhabitable_dwellings','dwellings')}
PILOTS = {('caldas','manizales'):'17001', ('risaralda','pereira'):'66001',
          ('valle del cauca','cali'):'76001', ('valle del cauca','santiago de cali'):'76001'}

def norm(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', s.casefold()) if not unicodedata.combining(c)).split())

def prepare(path):
    raw = path.read_bytes()
    doc = json.loads(raw.decode('utf-8-sig'))
    daily = doc['detalle_diario']
    if not isinstance(daily,dict) or not daily:
        raise ValueError('Expected nonempty detalle_diario mapping')
    digest=hashlib.sha256(raw).hexdigest()
    rows=[]; seen=set(); days=Counter(); missing=Counter(); dates={}; latest={}
    for day, records in sorted(daily.items()):
        if date.fromisoformat(day).isoformat()!=day or not isinstance(records,list):
            raise ValueError(f'Invalid daily snapshot: {day}')
        for rec in records:
            code=PILOTS.get((norm(rec['departamento']),norm(rec['municipio'])))
            if code is None: continue
            if (day,code) in seen:
                raise ValueError(f'Duplicate pilot municipality/date: {code} {day}')
            seen.add((day,code)); days[code]+=1
            dates.setdefault(code,[]).append(day)
            latest[code]={}
            for field,(metric,unit) in FIELDS.items():
                val=rec.get(field)
                if val is None:
                    missing[(code,field)]+=1; continue
                if type(val) not in (int,float) or not math.isfinite(val) or val<0 or val!=int(val):
                    raise ValueError(f'Unexpected count at {day} {code} {field}; review source')
                latest[code][field]=int(val)
                rows.append(dict(source='RUD_ARCHIVE',territory_code=code,
                    territory_level='municipality',domain='disaster_registration',period=day,
                    metric=metric,group_key='all',value=int(val),unit=unit,
                    evidence_type='archived_aggregate',sample_cases=None,share=None,
                    share_margin_min=None,source_url=URL,source_as_of=str(doc.get('generado') or ''),
                    notes=f'Public municipal cumulative RUD registration snapshot via third-party archive; not a new daily count or verified beneficiary list; source field={field}; file SHA256={digest}'))
    if set(days)!=set(PILOTS.values()):
        raise ValueError(f'Pilot municipality missing from archive: {sorted(set(PILOTS.values())-set(days))}; review department/municipality names')
    if not rows: raise ValueError('No usable metrics')
    return rows,days,dates,missing,latest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--file',type=Path,default=ROOT/'data/raw/rud/rud_history.json')
    p.add_argument('--apply',action='store_true')
    a=p.parse_args()
    rows,days,dates,missing,latest=prepare(a.file)
    for code in sorted(days):
        print(code, 'snapshots:', days[code], 'from', dates[code][0], 'to', dates[code][-1], 'latest:', latest[code])
    print('Missing metric values (not imputed):', dict(missing))
    print('Prepared',len(rows),'metric records; historical snapshots are not additive.')
    if not a.apply:
        print('Dry run: no database writes.'); return
    from ingest import load,METRIC_DDL
    load(SimpleNamespace(database='territorial_recovery'), [('source_metrics_v1',METRIC_DDL,rows)])

if __name__=='__main__': main()
