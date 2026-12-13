#!/usr/bin/env python3
"""Non-destructive ClickHouse loader. Run locally, never share credentials."""
import argparse, hashlib, json, os, re, sys
from pathlib import Path
from getpass import getpass
import requests
BASE = Path(__file__).resolve().parents[2] / 'data' / 'processed'
BARRIOS='https://services3.arcgis.com/Zdpg0E6lri7EggIc/ArcGIS/rest/services/Barrios_del_municipio_de_Pereira/FeatureServer/0'
DANE='https://www.dane.gov.co/files/geoportal-provisional/'

def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def hash_rows(rows): return hashlib.sha256('\n'.join(sorted(canonical(r) for r in rows)).encode()).hexdigest()
def qget(url,params):
 r=requests.get(url,params=params,timeout=(15,180));r.raise_for_status();d=r.json()
 if 'error' in d: raise RuntimeError(str(d['error']))
 return d

def geometry_row(geom,props,identifier,layer,name,comuna,source,reference):
 from shapely.geometry import MultiPolygon,mapping
 from shapely.ops import orient
 from pyproj import Geod
 if geom is None or geom.is_empty or not geom.is_valid: raise ValueError(f'Empty or invalid geometry {identifier}; repair and review separately.')
 if geom.geom_type=='Polygon': geom=MultiPolygon([geom])
 if geom.geom_type!='MultiPolygon': raise ValueError(f'Unexpected geometry {geom.geom_type}')
 # Broad Pereira sanity envelope, not an authoritative municipal boundary.
 a,b,c,d=geom.bounds
 if not (-76.3<a<=c<-75.0 and 4.2<b<=d<5.3): raise ValueError(f'Geometry outside Pereira sanity envelope: {identifier} {geom.bounds}')
 geom=MultiPolygon([orient(poly,sign=1) for poly in geom.geoms])
 geod=Geod(ellps='WGS84'); area=sum(abs(geod.geometry_area_perimeter(poly)[0]) for poly in geom.geoms)
 return dict(municipality_code='66001',layer=layer,feature_id=str(identifier),name=str(name or ''),comuna_code=str(comuna or ''),reference_period=reference,source_url=source,geometry_wkt=geom.wkt,geometry_geojson=canonical(mapping(geom)),centroid_lon=geom.centroid.x,centroid_lat=geom.centroid.y,area_m2=area,attributes_json=canonical(props))

def barrios():
 from shapely.geometry import shape
 meta=qget(BARRIOS,{'f':'json'});oid=meta.get('objectIdField') or 'FID'
 if 'pereira' not in meta.get('name','').lower(): raise ValueError('Unexpected service name')
 ids=qget(BARRIOS+'/query',{'where':'1=1','returnIdsOnly':'true','f':'json'}).get('objectIds') or []
 if not ids or len(ids)!=len(set(ids)): raise ValueError('Missing/duplicate object IDs')
 count=qget(BARRIOS+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'})['count']
 if count!=len(ids): raise ValueError('Count/ID list mismatch')
 rows=[]; received=[]
 for i in range(0,len(ids),100):
  chunk=ids[i:i+100]
  data=qget(BARRIOS+'/query',{'objectIds':','.join(map(str,chunk)),'outFields':'*','returnGeometry':'true','outSR':4326,'f':'geojson'})
  if data.get('exceededTransferLimit'): raise ValueError('Transfer limit exceeded')
  if data.get('type')!='FeatureCollection': raise ValueError('Not GeoJSON')
  for f in data['features']:
   pr=f['properties']; fid=pr[oid];received.append(fid)
   # Avoid unnecessary personal/editor metadata.
   pr={k:v for k,v in pr.items() if k.lower() not in ('creator','editor')}
   rows.append(geometry_row(shape(f['geometry']),pr,fid,'barrio',pr.get('NOMBRE') or pr.get('NOM_POPULA'),pr.get('CODCOM'),BARRIOS,'source_snapshot'))
 if sorted(received)!=sorted(ids): raise ValueError('Feature IDs not equal to source ID list')
 return rows

def mgn(path,field,layer):
 import geopandas as gpd
 from pyogrio import read_info
 info=read_info(path,layer=layer)
 if field not in info['fields']: raise ValueError(f'Unknown code field {field}; available: {list(info["fields"])}')
 # Select the entire block code by its municipality prefix. Full layer read is intentional
 # to avoid provider-specific SQL filter issues; national files may need substantial RAM.
 g=gpd.read_file(path,layer=layer)
 if g.crs is None: raise ValueError('Missing CRS; do not assume WGS84')
 g=g[g[field].astype(str).str.startswith('66001')].copy().to_crs(4326)
 if g.empty: raise ValueError('No Pereira features; inspect code field and source layer')
 if g[field].isna().any() or g[field].astype(str).duplicated().any(): raise ValueError('The field must be a unique FULL census block code, not municipality code')
 rows=[]
 for _,r in g.iterrows():
  pr=json.loads(r.drop(labels=[g.geometry.name]).to_json(date_format='iso'))
  rows.append(geometry_row(r.geometry,pr,r[field],'census_block','',None,DANE,'2018'))
 return rows

METRIC_DDL='''CREATE TABLE IF NOT EXISTS {db}.source_metrics_v1 (
 snapshot_id String, row_id String, source LowCardinality(String), territory_code String,
 territory_level LowCardinality(String), domain LowCardinality(String), period String,
 metric String, group_key String, value Float64, unit LowCardinality(String),
 evidence_type LowCardinality(String), sample_cases Nullable(UInt64), share Nullable(Float64),
 share_margin_min Nullable(Float64), source_url String, source_as_of String, notes String
) ENGINE=ReplacingMergeTree ORDER BY (source,territory_level,territory_code,domain,period,metric,group_key,snapshot_id,row_id)'''
GEO_DDL='''CREATE TABLE IF NOT EXISTS {db}.source_geometries_v1 (
 snapshot_id String, row_id String, municipality_code FixedString(5), layer LowCardinality(String),
 feature_id String, name String, comuna_code String, reference_period String, source_url String,
 geometry_wkt String, geometry_geojson String, centroid_lon Float64, centroid_lat Float64,
 area_m2 Float64, attributes_json String
) ENGINE=ReplacingMergeTree ORDER BY (municipality_code,layer,snapshot_id,feature_id,row_id)'''

def load(args,datasets):
 db=args.database
 if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',db): raise ValueError('Invalid database name')
 host=os.environ.get('CLICKHOUSE_HOST','joqti3k0qx.us-east1.gcp.clickhouse.cloud')
 if not re.fullmatch(r'[A-Za-z0-9.-]+',host): raise ValueError('Host must be a bare hostname')
 user=os.environ.get('CLICKHOUSE_USERNAME','default')
 password=os.environ.get('CLICKHOUSE_PASSWORD') or getpass(f'ClickHouse password for {user}: ')
 url=f'https://{host}:{int(os.environ.get("CLICKHOUSE_PORT","8443"))}/'
 session=requests.Session(); session.auth=(user,password)
 def sql(query,body=None):
  r=session.post(url,params={'query':query},data=body,timeout=(15,180))
  if not r.ok: raise RuntimeError(f'ClickHouse HTTP {r.status_code}: {r.text[:1200]}')
  return r.text
 print('Connected:',sql('SELECT currentUser(), version()').strip())
 for table,ddl,rows in datasets:
  sql(ddl.format(db=db)); snapshot=hash_rows(rows)
  prepared=[dict(r,snapshot_id=snapshot,row_id=hashlib.sha256(canonical(r).encode()).hexdigest()) for r in rows]
  expected={r['row_id'] for r in prepared}
  if len(expected)!=len(prepared): raise ValueError('Duplicate rows in dataset')
  def existing(): return set(sql(f"SELECT row_id FROM {db}.{table} FINAL WHERE snapshot_id='{snapshot}' FORMAT TSV").splitlines())
  have=existing()
  if have-expected: raise RuntimeError('Unexpected rows already present in this snapshot')
  todo=[r for r in prepared if r['row_id'] not in have]
  for i in range(0,len(todo),200):
   payload=''.join(canonical(r)+'\n' for r in todo[i:i+200]).encode()
   sql(f'INSERT INTO {db}.{table} FORMAT JSONEachRow',payload)
  if existing()!=expected: raise RuntimeError(f'Verification failed for {table}')
  print(f'{db}.{table}: inserted {len(todo)}, verified {len(expected)} distinct rows, snapshot {snapshot}')

def main():
 p=argparse.ArgumentParser();p.add_argument('--database',default='territorial_recovery');p.add_argument('--metrics',action='store_true');p.add_argument('--barrios',action='store_true');p.add_argument('--mgn',help='Path to extracted official integrated MGN/CNPV 2018 shapefile or layer');p.add_argument('--code-field',help='Full unique census block ID field');p.add_argument('--layer',help='Optional GDAL layer');p.add_argument('--inspect-mgn',help='Inspect fields/CRS of a local file without uploading');p.add_argument('--dry-run',action='store_true');a=p.parse_args()
 if a.inspect_mgn:
  from pyogrio import read_info
  print(read_info(a.inspect_mgn,layer=a.layer));return
 if not (a.metrics or a.barrios or a.mgn): a.metrics=True
 datasets=[]
 if a.metrics: datasets.append(('source_metrics_v1',METRIC_DDL,[json.loads(x) for x in (BASE/'metrics.jsonl').read_text().splitlines()]))
 if a.barrios: datasets.append(('source_geometries_v1',GEO_DDL,barrios()))
 if a.mgn:
  if not a.code_field: p.error('--mgn requires --code-field (full unique code; use --inspect-mgn first)')
  datasets.append(('source_geometries_v1',GEO_DDL,mgn(a.mgn,a.code_field,a.layer)))
 for table,ddl,rows in datasets:
  if not rows: raise ValueError('Empty dataset')
  print(f'Prepared {len(rows)} rows for {table}; snapshot {hash_rows(rows)}')
 if not a.dry_run: load(a,datasets)
if __name__=='__main__': main()
