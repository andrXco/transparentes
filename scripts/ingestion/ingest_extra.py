#!/usr/bin/env python3
"""Stage local public datasets without inventing their columns. Requires ingest.py next to this file."""
import argparse,csv,json,hashlib,re,sys
from pathlib import Path
from types import SimpleNamespace
from datetime import date,datetime
from decimal import Decimal
if __package__:
 from .ingest import load, canonical
else:  # Preserve direct CLI use alongside python -m scripts.ingestion.ingest_extra.
 from ingest import load, canonical
DDL='''CREATE TABLE IF NOT EXISTS {db}.source_raw_records_v1 (
 snapshot_id String, row_id String, dataset LowCardinality(String), file_name String,
 file_sha256 String, source_url String, source_part String, source_row UInt64,
 municipality_code String, attributes_json String
) ENGINE=ReplacingMergeTree ORDER BY (dataset,snapshot_id,row_id)'''
def get_path(obj,path):
 for k in path.split('.') if path else []:
  obj=obj[int(k)] if isinstance(obj,list) else obj[k]
 return obj
def clean(x):
 if isinstance(x,(date,datetime)):return x.isoformat()
 if isinstance(x,Decimal):return str(x)
 if isinstance(x,float) and not __import__('math').isfinite(x):return None
 return x
def read(a):
 p=Path(a.file); ext=p.suffix.lower()
 if ext=='.csv':
  with p.open(encoding=a.encoding,newline='') as f:
   if a.delimiter: dialect=a.delimiter
   else: dialect=csv.Sniffer().sniff(f.read(65536),delimiters=',;\t|').delimiter; f.seek(0)
   r=csv.reader(f,delimiter=dialect); header=next(r)
   if len(set(header))!=len(header) or any(not h.strip() for h in header):raise ValueError('Blank/duplicate CSV headers; inspect source first')
   for i,values in enumerate(r,2):
    if not values:continue
    if len(values)!=len(header):raise ValueError(f'CSV line {i}: wrong number of fields')
    yield 'csv',i,dict(zip(header,values))
 elif ext=='.json':
  with p.open(encoding=a.encoding) as f: obj=json.load(f)
  if a.inspect and isinstance(obj,dict) and not a.json_path:
   print('JSON top-level keys:',[(k,type(v).__name__,len(v) if isinstance(v,(list,dict)) else None) for k,v in obj.items()]); return
  obj=get_path(obj,a.json_path)
  if not isinstance(obj,list) or not all(isinstance(x,dict) for x in obj):raise ValueError('Provide --json-path to an array of record objects; do not guess nested structure')
  for i,row in enumerate(obj,1):yield a.json_path or 'root',i,row
 elif ext=='.xlsx':
  from openpyxl import load_workbook
  w=load_workbook(p,read_only=True,data_only=True)
  try:
   if a.inspect and not a.sheet:
    for s in w: print('Sheet:',s.title,'dimensions:',s.max_row,s.max_column); print('First rows:',list(s.iter_rows(max_row=min(5,s.max_row),values_only=True)))
    return
   if not a.sheet:raise ValueError('Specify --sheet and correct --header-row after inspection')
   s=w[a.sheet]; it=s.iter_rows(min_row=a.header_row,values_only=True); h=list(next(it)); keep=[j for j,x in enumerate(h) if x is not None]
   names=[str(h[j]) for j in keep]
   if len(names)!=len(set(names)):raise ValueError('Duplicate spreadsheet headers')
   for i,values in enumerate(it,a.header_row+1):
    if any(v is not None for v in values):yield a.sheet,i,{name:clean(values[j]) for j,name in zip(keep,names)}
  finally:w.close()
 else:raise ValueError('Only CSV, JSON and XLSX supported; shapefiles use the geographic loader')
def code(v):
 s=str(v).strip();s=re.sub(r'\.0+$','',s)
 return s.zfill(5) if s.isdigit() and len(s)<=5 else ''
def main():
 p=argparse.ArgumentParser();p.add_argument('file');p.add_argument('--dataset');p.add_argument('--source-url',default='');p.add_argument('--encoding',default='utf-8-sig');p.add_argument('--delimiter');p.add_argument('--json-path',default='');p.add_argument('--sheet');p.add_argument('--header-row',type=int,default=1);p.add_argument('--municipality-field');p.add_argument('--municipality',default='66001');p.add_argument('--all-rows',action='store_true');p.add_argument('--database',default='territorial_recovery');p.add_argument('--inspect',action='store_true');p.add_argument('--dry-run',action='store_true');a=p.parse_args()
 if a.inspect:
  from itertools import islice
  for part,i,r in islice(read(a),3): print(part,i, json.dumps(r,ensure_ascii=False,default=str)[:4000]);print('FIELDS:',list(r))
  return
 if not a.dataset or not a.source_url:p.error('--dataset and --source-url required')
 if not a.municipality_field and not a.all_rows:p.error('Choose --municipality-field or explicitly --all-rows after inspecting geographic coverage')
 if a.municipality_field and a.all_rows:p.error('Choose one scope')
 file=Path(a.file); digest=hashlib.file_digest(file.open('rb'),'sha256').hexdigest();rows=[];total=0
 for part,i,r in read(a):
  total+=1
  if a.municipality_field and a.municipality_field not in r:raise ValueError(f'Missing municipality field: {a.municipality_field}')
  m=code(r.get(a.municipality_field)) if a.municipality_field else ''
  if a.municipality_field and m!=a.municipality:continue
  rows.append(dict(dataset=a.dataset,file_name=file.name,file_sha256=digest,source_url=a.source_url,source_part=part,source_row=i,municipality_code=m,attributes_json=canonical(r)))
 if not rows:raise ValueError('No matching rows; inspect codes and source granularity')
 print(f'Read {total}; prepared {len(rows)}; SHA256 {digest}');print('First staged record:',str(rows[0])[:600])
 if not a.dry_run:load(SimpleNamespace(database=a.database),[('source_raw_records_v1',DDL,rows)])
if __name__=='__main__':main()
