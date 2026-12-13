-- Run in ClickHouse SQL Console, one statement at a time. Read-only source tables remain intact.
CREATE VIEW IF NOT EXISTS territorial_recovery.census_blocks_map_v1 AS
SELECT snapshot_id, municipality_code, feature_id,
 JSONExtractString(attributes_json,'CD_LC_CM') AS census_comuna_code,
 JSONExtractString(attributes_json,'NMB_LC_CM') AS census_comuna_name_raw,
 JSONExtractString(attributes_json,'CLAS_CCDGO') AS geographic_class,
 JSONExtractString(attributes_json,'ZU_CDIVI') AS population_centre_id,
 JSONExtractString(attributes_json,'DATO_ANM') AS anonymity,
 geometry_geojson, centroid_lon, centroid_lat, area_m2, reference_period, source_url,
 JSONExtract(attributes_json,'TP27_PERSO','Nullable(Float64)') AS population,
 JSONExtract(attributes_json,'TP19_INTE1','Nullable(Float64)') AS internet_yes,
 JSONExtract(attributes_json,'TP19_INTE2','Nullable(Float64)') AS internet_no,
 JSONExtract(attributes_json,'TP9_2_USO','Nullable(Float64)') AS mixed_use_units,
 if(internet_yes>=0 AND internet_no>=0,100*internet_no/nullIf(internet_yes+internet_no,0),NULL) AS internet_exclusion_pct
FROM territorial_recovery.source_geometries_v1 FINAL WHERE layer='census_block';

CREATE VIEW IF NOT EXISTS territorial_recovery.comuna_census_metrics_v1 AS
SELECT snapshot_id, municipality_code, census_comuna_code, any(census_comuna_name_raw) AS comuna_name_raw,
 count() AS blocks, sum(population) AS population, sum(internet_yes) AS internet_yes,
 sum(internet_no) AS internet_no, sum(mixed_use_units) AS mixed_use_units,
 round(100*sum(internet_no)/nullIf(sum(internet_yes)+sum(internet_no),0),2) AS internet_exclusion_pct
FROM territorial_recovery.census_blocks_map_v1
WHERE geographic_class='1' AND census_comuna_code!=''
GROUP BY snapshot_id,municipality_code,census_comuna_code;

CREATE VIEW IF NOT EXISTS territorial_recovery.crc_population_centre_v1 AS
SELECT snapshot_id, municipality_code,
 JSONExtractString(attributes_json,'ID_CPOB') AS population_centre_id,
 JSONExtractString(attributes_json,'CPOB') AS population_centre_name,
 toUInt16OrNull(JSONExtractString(attributes_json,'ANNO')) AS year,
 toUInt8OrNull(JSONExtractString(attributes_json,'TRIMESTRE')) AS quarter,
 JSONExtractString(attributes_json,'TECNOLOGIA') AS technology,
 toUInt8OrNull(JSONExtractString(attributes_json,'NIVEL_SENAL')) AS signal_level,
 toFloat64OrNull(replaceAll(JSONExtractString(attributes_json,'AREA_CPOB'),',','.')) AS area_km2,
 toFloat64OrNull(replaceAll(JSONExtractString(attributes_json,'AREA_COB_CLARO'),',','.')) AS claro_km2,
 toFloat64OrNull(replaceAll(JSONExtractString(attributes_json,'AREA_COB_MOVISTAR'),',','.')) AS movistar_km2,
 toFloat64OrNull(replaceAll(JSONExtractString(attributes_json,'AREA_COB_TIGO'),',','.')) AS tigo_km2,
 toFloat64OrNull(replaceAll(JSONExtractString(attributes_json,'AREA_COB_WOM'),',','.')) AS wom_km2
FROM territorial_recovery.source_raw_records_v1 FINAL WHERE dataset='crc_mobile_coverage';

