-- Select one snapshot, never aggregate multiple releases without a version policy.
SELECT census_comuna_code, comuna_name_raw, blocks, population, internet_yes,internet_no,internet_exclusion_pct
FROM territorial_recovery.comuna_census_metrics_v1 WHERE municipality_code='66001'
AND snapshot_id='2f25e51df78d707cb6b656187d6b30239d8ee97a1975fe48b06f4f075c9ff2bd'
ORDER BY internet_exclusion_pct DESC;
