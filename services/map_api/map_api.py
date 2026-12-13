"""Read-only public geographic API for Transparentes (Pereira pilot)."""
import json
import os
import re
import time
from collections import OrderedDict
from threading import Lock
from typing import Literal

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from shapely.strtree import STRtree
from shapely.geometry import box, shape

app = FastAPI(title='Transparentes — Territorial API', version='0.2.0')
origins = [x.strip() for x in os.getenv('API_CORS_ORIGINS', '').split(',') if x.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=['GET'], allow_headers=['Content-Type'])
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)

class BoundedCache:
    """Per-instance, demand-driven cache. Never refreshes in the background."""
    def __init__(self, capacity, ttl):
        self.capacity, self.ttl = capacity, ttl
        self.items = OrderedDict()
        self.lock = Lock()

    def get(self, key, load):
        # Serializes cold loads to avoid a stampede of identical SQL queries.
        with self.lock:
            now = time.monotonic()
            if key in self.items:
                expires, value = self.items[key]
                if now < expires:
                    self.items.move_to_end(key)
                    return value
                del self.items[key]
            value = load()  # errors are not cached
            self.items[key] = (time.monotonic() + self.ttl, value)
            while len(self.items) > self.capacity:
                self.items.popitem(last=False)
            return value

    def clear(self):
        with self.lock:
            self.items.clear()

metadata_cache = BoundedCache(16, 900)
feature_cache = BoundedCache(2, 3600)
metric_cache = BoundedCache(512, 3600)

@app.middleware('http')
async def cache_headers(request, call_next):
    response = await call_next(request)
    if request.method == 'GET' and response.status_code == 200 and request.url.path.startswith('/api/v1/'):
        response.headers['Cache-Control'] = 'private, max-age=300'
    else:
        response.headers['Cache-Control'] = 'no-store'
    return response

DB = 'territorial_recovery' 
Layer = Literal['census_block', 'barrio']


def select(sql, **params):
    host = os.getenv('CLICKHOUSE_HOST', '')
    user = os.getenv('CLICKHOUSE_USERNAME', '')
    password = os.getenv('CLICKHOUSE_PASSWORD', '')
    if not re.fullmatch(r'[A-Za-z0-9.-]+', host) or not user or not password:
        raise HTTPException(503, 'Database connection not configured')
    try:
        response = requests.post(
            f'https://{host}:{int(os.getenv("CLICKHOUSE_PORT", "8443"))}/',
            auth=(user, password),
            params={'readonly': 1, **{f'param_{k}': v for k, v in params.items()}},
            data=(sql + ' FORMAT JSON').encode(), timeout=(10, 60),
        )
        response.raise_for_status()
        return response.json()['data']
    except requests.Timeout:
        raise HTTPException(503, 'Database temporarily unavailable', headers={'Retry-After': '5'}) from None
    except (requests.RequestException, ValueError, KeyError):
        raise HTTPException(502, 'Database query failed; check server logs/configuration') from None


def municipality_check(code):
    if not re.fullmatch(r'\d{5}', code):
        raise HTTPException(422, 'Expected a five-digit DIVIPOLA code')
    if code != '66001':
        raise HTTPException(404, 'Only Pereira is currently supported')


def clean_name(value):
    if value and any(c in value for c in ('Ã', 'Â')):
        try:
            return value.encode('latin1').decode('utf8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return value


def snapshot_for(municipality, layer, snapshot_id):
    rows = metadata_cache.get(('snapshots', municipality, layer), lambda: select(f'''SELECT snapshot_id, count() AS records FROM {DB}.source_geometries_v1 FINAL
        WHERE municipality_code={{m:String}} AND layer={{l:String}} GROUP BY snapshot_id''', m=municipality, l=layer))
    ids = [r['snapshot_id'] for r in rows]
    if not ids:
        raise HTTPException(404, 'Layer unavailable')
    if snapshot_id is None:
        if len(ids) != 1:
            raise HTTPException(409, 'Select a snapshot_id from /api/v1/layers')
        return ids[0]
    if snapshot_id not in ids:
        raise HTTPException(404, 'Unknown snapshot')
    return snapshot_id


@app.get('/health/live')
def live():
    return {'status': 'ok'}  # Does not wake ClickHouse.


@app.get('/health')
def health():
    select('SELECT 1 AS ok')
    return {'status': 'ok', 'database_access': 'read_only'}


@app.get('/api/v1/territories')
def territories():
    return [{'municipality_code': '66001', 'name': 'Pereira', 'department': 'Risaralda'}]


@app.get('/api/v1/layers')
def layers(municipality: str = '66001'):
    municipality_check(municipality)
    rows = metadata_cache.get(('layers', municipality), lambda: select(f'''SELECT layer,snapshot_id,reference_period,any(source_url) AS source_url,count() AS records
        FROM {DB}.source_geometries_v1 FINAL WHERE municipality_code={{m:String}}
        GROUP BY layer,snapshot_id,reference_period ORDER BY layer,snapshot_id''', m=municipality))
    return {'municipality_code': municipality, 'geographic_layers': rows,
            'pending_layers': ['disaster_damage', 'assessment_extent', 'recovery', 'population_centre_boundaries']}


@app.get('/api/v1/map/features')
def features(municipality: str = '66001', layer: Layer = 'census_block', snapshot_id: str | None = None,
             bbox: str | None = None, offset: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=1000)):
    municipality_check(municipality)
    sid = snapshot_for(municipality, layer, snapshot_id)
    window = None
    if bbox:
        try:
            w,s,e,n = map(float, bbox.split(','))
            if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
                raise ValueError()
            window = box(w,s,e,n)
        except ValueError:
            raise HTTPException(422, 'bbox must be west,south,east,north') from None
    result, index = feature_cache.get((municipality, layer, sid), lambda: load_features(municipality, layer, sid))
    if window is None:
        matching = range(len(result))
    else:
        matching = sorted(int(i) for i in index.query(window, predicate='intersects'))
    total = len(matching)
    return {'type':'FeatureCollection','features':[result[i] for i in matching[offset:offset+limit]],
            'snapshot_id':sid,'total_matching':total,
            'next_offset':offset+limit if offset+limit<total else None}


def load_features(municipality, layer, sid):
    # One bounded full snapshot read per cache miss, not per map pan/page.
    rows = select(f'''SELECT feature_id,name,comuna_code,geometry_geojson,reference_period,source_url,
        JSONExtractString(attributes_json,'CD_LC_CM') AS census_comuna_code,
        JSONExtractString(attributes_json,'NMB_LC_CM') AS census_comuna_name,
        JSONExtract(attributes_json,'TP19_INTE1','Nullable(Float64)') AS internet_yes,
        JSONExtract(attributes_json,'TP19_INTE2','Nullable(Float64)') AS internet_no
        FROM {DB}.source_geometries_v1 FINAL
        WHERE municipality_code={{m:String}} AND layer={{l:String}} AND snapshot_id={{sid:String}}
        ORDER BY feature_id LIMIT 10001''', m=municipality,l=layer,sid=sid)
    if len(rows) > 10000:
        raise HTTPException(503, 'Snapshot exceeds pilot cache limit; use spatial tiles')
    result, geometries = [], []
    for r in rows:
        geom = json.loads(r['geometry_geojson'])
        geometries.append(shape(geom))
        props = {'zone_id':r['feature_id'], 'name':clean_name(r['name']), 'layer':layer,
                 'comuna_code':r['census_comuna_code'] if layer=='census_block' else r['comuna_code'],
                 'comuna_name':clean_name(r['census_comuna_name']) if layer=='census_block' else None,
                 'reference_period':r['reference_period'], 'source_url':r['source_url']}
        if layer == 'census_block':
            y,n = r['internet_yes'],r['internet_no']
            props['internet_exclusion_pct'] = round(100*n/(y+n),2) if y is not None and n is not None and y>=0 and n>=0 and y+n>0 else None
            props['internet_known_responses'] = y+n if y is not None and n is not None and y>=0 and n>=0 else None
        result.append({'type':'Feature','id':r['feature_id'],'geometry':geom,'properties':props})
    return result, STRtree(geometries)


@app.get('/api/v1/zones/{zone_id}/metrics')
def metrics(zone_id: str, municipality: str = '66001', snapshot_id: str | None = None):
    municipality_check(municipality)
    sid = snapshot_for(municipality, 'census_block', snapshot_id)
    rows = metric_cache.get((municipality, sid, zone_id), lambda: select(f'''SELECT feature_id,reference_period,source_url,
        JSONExtract(attributes_json,'TP27_PERSO','Nullable(Float64)') AS population,
        JSONExtract(attributes_json,'TP19_INTE1','Nullable(Float64)') AS internet_yes,
        JSONExtract(attributes_json,'TP19_INTE2','Nullable(Float64)') AS internet_no,
        JSONExtract(attributes_json,'TP9_2_USO','Nullable(Float64)') AS mixed_use_units
        FROM {DB}.source_geometries_v1 FINAL WHERE municipality_code={{m:String}} AND layer='census_block'
        AND snapshot_id={{sid:String}} AND feature_id={{z:String}} LIMIT 2''', m=municipality,sid=sid,z=zone_id))
    if not rows:
        raise HTTPException(404,'Unknown census block')
    if len(rows)!=1:
        raise HTTPException(409,'Duplicate feature identifiers')
    r=rows[0]; y,n=r['internet_yes'],r['internet_no']
    den=y+n if y is not None and n is not None and y>=0 and n>=0 else None
    return {'zone_id':zone_id,'snapshot_id':sid,'reference_period':r['reference_period'],'source_url':r['source_url'],
            'evidence_type':'published_census_aggregate','metrics':[
                {'metric':'population','value':r['population'],'unit':'persons'},
                {'metric':'mixed_use_units','value':r['mixed_use_units'],'unit':'units'},
                {'metric':'dwelling_internet_exclusion','value':round(100*n/den,2) if den else None,'unit':'percent','numerator':n,'denominator':den}]}


DisasterRole = Literal['damage', 'transportation', 'road_barrier', 'area_of_interest', 'assessment_extent']
MunicipalSource = Literal['DANE_IPM', 'DANE_CENU', 'RUD_ARCHIVE', 'RUD_CONSOLIDATED']


def pilot_code(code):
    if code not in ('66001', '76001', '17001'):
        raise HTTPException(404, 'Municipality unavailable')


def disaster_catalog(municipality):
    return metadata_cache.get(('disaster_catalog', municipality), lambda: select(f"""SELECT
        layer_role, product_id, snapshot_id, observed_at, source_url, count() AS records
        FROM {DB}.source_disaster_geometries_v1 FINAL WHERE municipality_code={{m:String}}
        GROUP BY layer_role,product_id,snapshot_id,observed_at,source_url
        ORDER BY layer_role,snapshot_id,product_id,observed_at""", m=municipality))


@app.get('/api/v1/disaster/layers')
def disaster_layers(municipality: str = '66001'):
    municipality_check(municipality)
    return {'municipality_code': municipality, 'layers': disaster_catalog(municipality)}


def disaster_features(municipality, role, sid):
    def load():
        rows = select(f"""SELECT feature_id,product_id,snapshot_id,observed_at,source_url,
            geometry_geojson,JSONExtractString(attributes_json,'damage_gra') AS damage_category
            FROM {DB}.source_disaster_geometries_v1 FINAL
            WHERE municipality_code={{m:String}} AND layer_role={{r:String}} AND snapshot_id={{sid:String}}
            ORDER BY product_id,feature_id LIMIT 10001""", m=municipality,r=role,sid=sid)
        if len(rows) > 10000:
            raise HTTPException(503, 'Snapshot exceeds pilot cache limit; use spatial tiles')
        features, geometries = [], []
        for row in rows:
            geom = json.loads(row['geometry_geojson'])
            geometries.append(shape(geom))
            props = {k: row[k] for k in ('feature_id','product_id','snapshot_id','observed_at','source_url')}
            props.update(layer_role=role, damage_category=row['damage_category'] or None)
            features.append({'type':'Feature', 'id':row['product_id'] + ':' + row['feature_id'],
                             'geometry':geom, 'properties':props})
        return features, STRtree(geometries)
    return feature_cache.get(('disaster',municipality,role,sid), load)


@app.get('/api/v1/map/damage')
def damage_features(municipality: str = '66001', role: DisasterRole = 'damage',
                    snapshot_id: str | None = None, bbox: str | None = None,
                    offset: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=1000)):
    municipality_check(municipality)
    ids = sorted({r['snapshot_id'] for r in disaster_catalog(municipality) if r['layer_role'] == role})
    if not ids:
        raise HTTPException(404, 'Disaster layer unavailable')
    if snapshot_id is None and len(ids) != 1:
        raise HTTPException(409, 'Select snapshot_id from /api/v1/disaster/layers')
    sid = snapshot_id or ids[0]
    if sid not in ids:
        raise HTTPException(404, 'Unknown snapshot')
    window = None
    if bbox:
        try:
            w,s,e,n = map(float,bbox.split(','))
            if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
                raise ValueError()
            window = box(w,s,e,n)
        except ValueError:
            raise HTTPException(422, 'bbox must be west,south,east,north') from None
    rows,index = disaster_features(municipality,role,sid)
    matching = range(len(rows)) if window is None else sorted(int(i) for i in index.query(window,predicate='intersects'))
    total = len(matching)
    return {'type':'FeatureCollection', 'features':[rows[i] for i in matching[offset:offset+limit]],
            'snapshot_id':sid, 'total_matching':total,
            'next_offset':offset+limit if offset+limit<total else None}


@app.get('/api/v1/zones/{zone_id}/impact')
def zone_impact(zone_id: str, municipality: str = '66001', layer: Layer = 'census_block',
                snapshot_id: str | None = None):
    municipality_check(municipality)
    sid = snapshot_for(municipality,layer,snapshot_id)
    def load():
        zones = select(f"""SELECT feature_id FROM {DB}.source_geometries_v1 FINAL
            WHERE municipality_code={{m:String}} AND layer={{l:String}} AND snapshot_id={{sid:String}}
            AND feature_id={{z:String}} LIMIT 2""",m=municipality,l=layer,sid=sid,z=zone_id)
        if not zones:
            raise HTTPException(404, 'Unknown zone')
        if len(zones) != 1:
            raise HTTPException(409, 'Duplicate zone identifiers')
        releases = select(f"""SELECT disaster_snapshot_id,method_version,match_status,count() AS observations
            FROM {DB}.spatial_crosswalk_v1 FINAL
            WHERE municipality_code={{m:String}} AND zone_layer={{l:String}} AND zone_snapshot_id={{sid:String}}
            GROUP BY disaster_snapshot_id,method_version,match_status
            ORDER BY disaster_snapshot_id,method_version,match_status""",m=municipality,l=layer,sid=sid)
        rows = select(f"""SELECT method_version,disaster_snapshot_id,zone_snapshot_id,zone_layer,zone_id,
            building_observations,destroyed,damaged,possibly_damaged,road_barriers,assessment_coverage
            FROM {DB}.zone_observed_impact_v1
            WHERE municipality_code={{m:String}} AND zone_layer={{l:String}}
            AND zone_snapshot_id={{sid:String}} AND zone_id={{z:String}}
            ORDER BY disaster_snapshot_id,method_version""",m=municipality,l=layer,sid=sid,z=zone_id)
        return {'zone_id':zone_id,'municipality_code':municipality,'layer':layer,'snapshot_id':sid,
                'status':'observed' if rows else 'no_observations' if releases else 'crosswalk_unavailable',
                'assessment_coverage':'unknown','releases':releases,'observations':rows}
    return metric_cache.get(('impact',municipality,layer,sid,zone_id),load)


@app.get('/api/v1/municipalities/{code}/impact')
def municipal_impact(code: str, source: MunicipalSource = 'RUD_CONSOLIDATED',
                     snapshot_id: str | None = None, offset: int = Query(0,ge=0),
                     limit: int = Query(500,ge=1,le=1000)):
    pilot_code(code)
    releases = metadata_cache.get(('municipal',code,source), lambda: select(f"""SELECT snapshot_id,count() AS records
        FROM {DB}.source_metrics_v1 FINAL WHERE territory_code={{m:String}}
        AND territory_level='municipality' AND source={{s:String}} GROUP BY snapshot_id ORDER BY snapshot_id""",m=code,s=source))
    ids = [r['snapshot_id'] for r in releases]
    if not ids:
        raise HTTPException(404,'Municipal source unavailable')
    if snapshot_id is None and len(ids) != 1:
        raise HTTPException(409,'Select snapshot_id', headers={'Cache-Control':'no-store'})
    sid = snapshot_id or ids[0]
    if sid not in ids:
        raise HTTPException(404,'Unknown snapshot')
    rows = metric_cache.get(('municipal',code,source,sid,offset,limit),lambda: select(f"""SELECT
        row_id,source,territory_code,territory_level,domain,period,metric,group_key,value,unit,
        evidence_type,source_url,source_as_of,notes FROM {DB}.source_metrics_v1 FINAL
        WHERE territory_code={{m:String}} AND territory_level='municipality'
        AND source={{s:String}} AND snapshot_id={{sid:String}}
        ORDER BY period,metric,domain,group_key,row_id LIMIT {{lim:UInt32}} OFFSET {{off:UInt32}}""",
        m=code,s=source,sid=sid,lim=limit,off=offset))
    total = int(next(r['records'] for r in releases if r['snapshot_id']==sid))
    return {'municipality_code':code,'source':source,'snapshot_id':sid,'records':rows,
            'available_snapshots':releases,'total_matching':total,'next_offset':offset+limit if offset+limit<total else None}


@app.get('/api/v1/municipalities/{code}/sources')
def municipal_sources(code: str):
    pilot_code(code)
    rows = metadata_cache.get(('municipal_sources',code),lambda: select(f"""SELECT source,snapshot_id,
        min(period) AS first_period,max(period) AS last_period,count() AS records
        FROM {DB}.source_metrics_v1 FINAL WHERE territory_code={{m:String}}
        AND territory_level='municipality' AND source IN ('DANE_IPM','DANE_CENU','RUD_ARCHIVE','RUD_CONSOLIDATED')
        GROUP BY source,snapshot_id ORDER BY source,snapshot_id""",m=code))
    return {'municipality_code':code,'sources':rows,'base_map_available':code=='66001'}
