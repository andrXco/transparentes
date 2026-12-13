-- Run statements separately. Select one snapshot per source/layer before aggregating.
-- 1. Inventory
SELECT source, territory_level, snapshot_id, count() AS records
FROM territorial_recovery.source_metrics_v1 FINAL
GROUP BY source, territory_level, snapshot_id ORDER BY source;

SELECT layer, snapshot_id, count() AS records, uniqExact(feature_id) AS unique_features
FROM territorial_recovery.source_geometries_v1 FINAL
GROUP BY layer,snapshot_id ORDER BY layer;

-- 2. IPM comparison: historical baseline, not current disaster impact.
SELECT metric, domain, value
FROM territorial_recovery.source_metrics_v1 FINAL
WHERE source='DANE_IPM' AND period='2018'
AND metric IN ('ipm','informal_work','low_educational_attainment','economic_dependency','no_health_insurance')
ORDER BY metric,domain;

-- 3. Inspect anonymization flags and sample values first; do not sum without checking dictionary.
SELECT JSONExtractString(attributes_json,'DATO_ANM') AS anonymity, count() AS blocks
FROM territorial_recovery.source_geometries_v1 FINAL
WHERE municipality_code='66001' AND layer='census_block'
GROUP BY anonymity ORDER BY blocks DESC;

-- 4. Block diagnostics. Descriptive ratios only; filter to verified publishable block flags and snapshot before interpretation.
WITH JSONExtract(attributes_json,'TP19_INTE1','Nullable(Float64)') AS yes_internet,
JSONExtract(attributes_json,'TP19_INTE2','Nullable(Float64)') AS no_internet,
JSONExtract(attributes_json,'TP19_INTE9','Nullable(Float64)') AS unknown_internet
SELECT feature_id, snapshot_id, JSONExtractString(attributes_json,'DATO_ANM') AS anonymity,
centroid_lon,centroid_lat,yes_internet,no_internet,unknown_internet,
if(yes_internet>=0 AND no_internet>=0 AND yes_internet+no_internet>=20,
100*no_internet/nullIf(yes_internet+no_internet,0),NULL) AS exclusion_pct
FROM territorial_recovery.source_geometries_v1 FINAL
WHERE municipality_code='66001' AND layer='census_block'
LIMIT 50;

-- 5. Labour market time series; unemployment is distinct from informality.
SELECT period,value AS unemployment_pct
FROM territorial_recovery.source_metrics_v1 FINAL
WHERE source='DANE_GEIH' AND metric='unemployment_rate' AND territory_level='metropolitan_area'
ORDER BY period;

-- 6. EMICRON: approximate departmental exploratory estimates; shares refer to all groups.
SELECT metric,group_key,value,sample_cases,100*share AS share_pct,100*share_margin_min AS minimum_margin_pp,notes
FROM territorial_recovery.source_metrics_v1 FINAL WHERE source='DANE_EMICRON' ORDER BY metric,group_key;

-- 7. Extra raw source inventory (after ingestion)
SELECT dataset,source_part,file_sha256,snapshot_id,count() AS rows
FROM territorial_recovery.source_raw_records_v1 FINAL GROUP BY dataset,source_part,file_sha256,snapshot_id;
