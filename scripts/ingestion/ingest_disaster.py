#!/usr/bin/env python3
"""Stage an explicitly selected public satellite vector layer. Requires existing ingest.py.
Does not ingest RUD person records. Does not infer damage classes or deduplicate across products.
"""
import argparse, hashlib, json
from pathlib import Path
from types import SimpleNamespace
if __package__:
 from .ingest import load, canonical, hash_rows
else:  # Preserve direct CLI use alongside python -m scripts.ingestion.ingest_disaster.
 from ingest import load, canonical, hash_rows
DDL = '''CREATE TABLE IF NOT EXISTS {db}.source_disaster_geometries_v1 (
 snapshot_id String, row_id String, municipality_code FixedString(5),
 provider LowCardinality(String), activation_id String, product_id String,
 layer_role LowCardinality(String), feature_id String, observed_at String,
 source_url String, file_sha256 String, geometry_type LowCardinality(String),
 geometry_geojson String, attributes_json String
) ENGINE=ReplacingMergeTree ORDER BY (municipality_code,provider,activation_id,product_id,layer_role,snapshot_id,feature_id,row_id)'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('file');p.add_argument('--layer');p.add_argument('--inspect',action='store_true');p.add_argument('--dry-run',action='store_true');p.add_argument('--role',choices=['damage','assessment_extent',
 'area_of_interest','transportation','road_barrier']);p.add_argument('--product-id');p.add_argument('--id-field');p.add_argument('--observed-at');p.add_argument('--database',default='territorial_recovery');a=p.parse_args()
 import pyogrio
 if a.inspect:
  print(pyogrio.list_layers(a.file));print(pyogrio.read_info(a.file,layer=a.layer));
  print(pyogrio.read_dataframe(a.file,layer=a.layer,max_features=3,read_geometry=False).to_string(index=False));return
 if not (a.role and a.product_id and a.observed_at):p.error('Supply role, exact product-id and observation timestamp from product metadata')
 if 'AOI02' not in a.product_id.upper() or 'EMSR916' not in a.product_id.upper():p.error('Pereira pilot requires verified EMSR916 AOI02 product ID')
 from shapely.geometry import mapping
 import geopandas as gpd
 g=gpd.read_file(a.file,layer=a.layer)
 if g.empty or g.crs is None:raise ValueError('Empty layer or missing CRS')
 g=g.to_crs(4326)
 file=Path(a.file)
 # For a shapefile hash its components, for a standalone vector file hash its bytes.
 files=sorted(file.parent.glob(file.stem+'.*')) if file.suffix.lower()=='.shp' else [file]
 h=hashlib.sha256()
 for f in files:
  if f.is_file():
   h.update(f.name.encode());h.update(hashlib.file_digest(f.open('rb'),'sha256').digest())
 digest=h.hexdigest();rows=[];ids=set()
 for i,(_,r) in enumerate(g.iterrows()):
  geom=r.geometry
  if geom is None or geom.is_empty or not geom.is_valid:raise ValueError(f'Invalid geometry at row {i}')
  allowed={'Polygon','MultiPolygon'} if a.role in ('assessment_extent','area_of_interest') else {'Point','MultiPoint','Polygon','MultiPolygon','LineString','MultiLineString'}
  if geom.geom_type not in allowed:raise ValueError(f'Unexpected geometry {geom.geom_type}')
  x1,y1,x2,y2=geom.bounds
  if not (-76.3<x1<=x2<-75 and 4.2<y1<=y2<5.3):raise ValueError(f'Outside broad Pereira sanity envelope: {geom.bounds}')
  props=json.loads(r.drop(labels=[g.geometry.name]).to_json(date_format='iso'))
  if a.id_field:
   fid=props.get(a.id_field)
   if fid is None or str(fid).strip()=='':raise ValueError(f'Missing feature ID on row {i}')
   fid=str(fid)
  else:fid=str(i) # source row identifier, valid within this exact file snapshot only
  if fid in ids:raise ValueError(f'Duplicate feature ID {fid}')
  ids.add(fid)
  rows.append(dict(municipality_code='66001',provider='Copernicus EMS',activation_id='EMSR916',product_id=a.product_id,layer_role=a.role,feature_id=fid,observed_at=a.observed_at,source_url='https://mapping.emergency.copernicus.eu/activations/EMSR916/',file_sha256=digest,geometry_type=geom.geom_type,geometry_geojson=canonical(mapping(geom)),attributes_json=canonical(props)))
 print(f'Prepared {len(rows)} {a.role} features, source SHA256 {digest}, snapshot {hash_rows(rows)}')
 if not a.dry_run:load(SimpleNamespace(database=a.database),[('source_disaster_geometries_v1',DDL,rows)])
if __name__=='__main__':main()
