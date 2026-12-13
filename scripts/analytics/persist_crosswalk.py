#!/usr/bin/env python3
"""Dry run by default. Persist the verified Pereira point-to-zone crosswalk.
Run from the repository root: uv run python scripts/analytics/persist_crosswalk.py --apply
Requires requests. No credentials in files. Only --apply writes derived data.
"""
import argparse, getpass, json, os
from collections import Counter
import requests

DB = 'territorial_recovery'
METHOD = 'point_in_polygon_v1'
DAMAGE = '3f62128609314bcb99a893dd8269201d92a201a69d619b415f3ee207f246937c'
BARRIER = '7ca8c6094ebdc6b8d6c9ebf69ec046ba4e1e5bf0e2db0d07426133b33cc7c773'
BLOCK = '2f25e51df78d707cb6b656187d6b30239d8ee97a1975fe48b06f4f075c9ff2bd'
BARRIO = '70545a5eae285d76523cfd26456b4b58afc803fdba6db18a0dfc7f9d464e713f'
TABLE = f'{DB}.spatial_crosswalk_v1'
VIEW = f'{DB}.zone_observed_impact_v1'
SCOPE = f"municipality_code='66001' AND method_version='{METHOD}' AND disaster_snapshot_id IN ('{DAMAGE}','{BARRIER}') AND zone_snapshot_id IN ('{BLOCK}','{BARRIO}')"
QUERY = f"""WITH
d AS (SELECT snapshot_id AS ds,feature_id AS obs,layer_role AS role, JSONExtractString(attributes_json,'damage_gra') AS category, JSONExtract(geometry_geojson,'coordinates','Tuple(Float64,Float64)') AS pt FROM {DB}.source_disaster_geometries_v1 FINAL WHERE municipality_code='66001' AND snapshot_id IN ('{DAMAGE}','{BARRIER}')),
g AS (SELECT snapshot_id AS zs,layer AS zl,feature_id AS zid,readWKTMultiPolygon(geometry_wkt) AS mp FROM {DB}.source_geometries_v1 FINAL WHERE municipality_code='66001' AND snapshot_id IN ('{BLOCK}','{BARRIO}')),
targets AS (SELECT DISTINCT zs,zl FROM g),
matches AS (SELECT ds,obs,zs,zl,arraySort(groupUniqArray(zid)) AS zone_ids FROM d CROSS JOIN g WHERE arrayExists(poly -> pointInPolygon(pt,poly[1]) AND NOT arrayExists(hole -> pointInPolygon(pt,hole),arraySlice(poly,2)),mp) GROUP BY ds,obs,zs,zl)
SELECT '66001' AS municipality_code,'{METHOD}' AS method_version,d.ds AS disaster_snapshot_id,d.obs AS observation_id,d.role AS observation_role,d.category AS damage_category,t.zs AS zone_snapshot_id,t.zl AS zone_layer,m.zone_ids AS zone_ids,multiIf(length(m.zone_ids)=0,'unmatched',length(m.zone_ids)=1,'matched','ambiguous') AS match_status FROM d CROSS JOIN targets AS t LEFT JOIN matches AS m ON d.ds=m.ds AND d.obs=m.obs AND t.zs=m.zs AND t.zl=m.zl SETTINGS join_use_nulls=0"""
DDL = f"""CREATE TABLE IF NOT EXISTS {TABLE} (
municipality_code FixedString(5),method_version LowCardinality(String),disaster_snapshot_id String,observation_id String,observation_role LowCardinality(String),damage_category String,zone_snapshot_id String,zone_layer LowCardinality(String),zone_ids Array(String),match_status LowCardinality(String)
) ENGINE=ReplacingMergeTree ORDER BY (municipality_code,method_version,disaster_snapshot_id,observation_id,zone_snapshot_id,zone_layer)"""
# This view is intentionally scoped to this specific evidence release. Only zones
# with matched observations appear. Missing rows are not proof of no damage.
VIEW_DDL = f"""CREATE VIEW IF NOT EXISTS {VIEW} AS
SELECT municipality_code, method_version, disaster_snapshot_id, zone_snapshot_id, zone_layer, zone_ids[1] AS zone_id,
countIf(observation_role='damage') AS building_observations,
countIf(observation_role='damage' AND damage_category='Destroyed') AS destroyed,
countIf(observation_role='damage' AND damage_category='Damaged') AS damaged,
countIf(observation_role='damage' AND damage_category='Possibly damaged') AS possibly_damaged,
countIf(observation_role='road_barrier') AS road_barriers,
'unknown' AS assessment_coverage
FROM {TABLE} FINAL WHERE {SCOPE} AND match_status='matched'
GROUP BY municipality_code,method_version,disaster_snapshot_id,zone_snapshot_id,zone_layer,zone_id"""
FIELDS = ('municipality_code','method_version','disaster_snapshot_id','observation_id','observation_role','damage_category','zone_snapshot_id','zone_layer','zone_ids','match_status')
KEY = ('municipality_code','method_version','disaster_snapshot_id','observation_id','zone_snapshot_id','zone_layer')
EXPECTED = {('damage','barrio','matched'):163,('damage','barrio','unmatched'):19,('damage','census_block','matched'):176,('damage','census_block','unmatched'):6,('road_barrier','barrio','matched'):10,('road_barrier','barrio','unmatched'):1,('road_barrier','census_block','matched'):1,('road_barrier','census_block','unmatched'):10}

def key(row): return tuple(row[k] for k in KEY)
def normalize(rows):
    result = {}
    for row in rows:
        r = {f:row[f] for f in FIELDS}
        k=key(r)
        if k in result: raise ValueError('Duplicate crosswalk key')
        ids=r['zone_ids']
        expected='unmatched' if not ids else 'matched' if len(ids)==1 else 'ambiguous'
        if ids != sorted(set(ids)) or r['match_status']!=expected: raise ValueError('Invalid match state')
        result[k]=r
    return result

def validate(rows):
    result=normalize(rows)
    counts=Counter((r['observation_role'],r['zone_layer'],r['match_status']) for r in result.values())
    if counts != EXPECTED or len(result)!=386:
        raise ValueError(f'Source counts changed; refusing to write: {counts}')
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    host=os.environ.get('CLICKHOUSE_HOST','joqti3k0qx.us-east1.gcp.clickhouse.cloud')
    port=os.environ.get('CLICKHOUSE_PORT','8443')
    user=os.environ.get('CLICKHOUSE_USERNAME','default')
    password=os.environ.get('CLICKHOUSE_PASSWORD') or getpass.getpass(f'ClickHouse SQL password for {user}: ')
    with requests.Session() as session:
        session.auth=(user,password)
        url=f'https://{host}:{port}/'
        def sql(query, data=None):
            response=session.post(url,params={'query':query} if data is not None else None,data=data if data is not None else query.encode(),timeout=(15,180))
            if not response.ok: raise RuntimeError(f'ClickHouse HTTP {response.status_code}: {response.text[:300]}')
            return response.text
        def select(query): return [json.loads(line) for line in sql(query+' FORMAT JSONEachRow').splitlines() if line.strip()]
        expected=validate(select(QUERY))
        for k,n in sorted(EXPECTED.items()): print(*k,n)
        print('Validated:',len(expected),'relations; 350 matched, 36 unmatched, 0 ambiguous')
        if not a.apply:
            print('Dry run: no writes');return
        sql(DDL)
        read_query=f"SELECT {','.join(FIELDS)} FROM {TABLE} FINAL WHERE {SCOPE}"
        existing=normalize(select(read_query))
        if any(k not in expected or expected[k]!=v for k,v in existing.items()):
            raise ValueError('Existing crosswalk differs; review before writing')
        missing=[v for k,v in expected.items() if k not in existing]
        if missing:
            sql(f"INSERT INTO {TABLE} ({','.join(FIELDS)}) FORMAT JSONEachRow", '\n'.join(json.dumps(r,ensure_ascii=False) for r in missing).encode())
        if normalize(select(read_query))!=expected: raise ValueError('Stored crosswalk verification failed')
        print(f'Inserted {len(missing)}; verified 386 distinct relations')
        sql(VIEW_DDL)
        rows=select(f'SELECT zone_layer,sum(building_observations) AS buildings,sum(destroyed) AS destroyed,sum(road_barriers) AS barriers FROM {VIEW} GROUP BY zone_layer ORDER BY zone_layer')
        print('Verified impact view:',json.dumps(rows,ensure_ascii=False))
        expected_view={'barrio':(163,70,10),'census_block':(176,73,1)}
        actual={r['zone_layer']:tuple(int(r[k]) for k in ('buildings','destroyed','barriers')) for r in rows}
        if actual!=expected_view: raise ValueError('Unexpected view totals; inspect existing view')
        print('Impact view validated. Grant SELECT on the two derived objects to the API reader separately.')

if __name__=='__main__': main()
