-- Owner-only template. Replace transparentes_reader with the existing reader role.
-- Apply only after verifying the persisted crosswalk and view. No ALL grants.
GRANT SELECT ON territorial_recovery.source_disaster_geometries_v1 TO transparentes_reader;
GRANT SELECT ON territorial_recovery.source_metrics_v1 TO transparentes_reader;
GRANT SELECT ON territorial_recovery.spatial_crosswalk_v1 TO transparentes_reader;
GRANT SELECT ON territorial_recovery.zone_observed_impact_v1 TO transparentes_reader;
-- Rollback only grants introduced by this increment, after checking prior grants.
-- REVOKE SELECT ON territorial_recovery.source_disaster_geometries_v1 FROM transparentes_reader;
-- REVOKE SELECT ON territorial_recovery.source_metrics_v1 FROM transparentes_reader;
-- REVOKE SELECT ON territorial_recovery.spatial_crosswalk_v1 FROM transparentes_reader;
-- REVOKE SELECT ON territorial_recovery.zone_observed_impact_v1 FROM transparentes_reader;
