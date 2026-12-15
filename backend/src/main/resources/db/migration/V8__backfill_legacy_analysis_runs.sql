-- Restore normalized history for analysis jobs created before V3 began linking
-- terminal jobs to evaluation_run / benchmark_run. Keep every source job intact.
-- Re-running the statements is safe: job links and the partial unique indexes
-- prevent duplicate rows.

WITH evaluation_artifacts AS (
    SELECT j.id AS job_id,
           j.created_at,
           j.finished_at,
           j.status,
           j.config_json,
           j.result_json,
           j.input_artifact_id,
           parsed.artifact_id
    FROM job j
    CROSS JOIN LATERAL (
        SELECT parsed_id.artifact_id
        FROM (
            SELECT value AS artifact_id_text
            FROM jsonb_array_elements_text(
                CASE WHEN jsonb_typeof(j.config_json -> 'artifactIds') = 'array'
                     THEN j.config_json -> 'artifactIds' ELSE '[]'::jsonb END
            ) AS ids(value)
            UNION ALL
            SELECT COALESCE(j.config_json ->> 'artifactId', j.input_artifact_id::text)
            WHERE COALESCE(
                jsonb_array_length(CASE WHEN jsonb_typeof(j.config_json -> 'artifactIds') = 'array'
                                        THEN j.config_json -> 'artifactIds' ELSE '[]'::jsonb END), 0
            ) = 0
        ) candidate
        CROSS JOIN LATERAL (
            SELECT CASE
                WHEN candidate.artifact_id_text ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
                THEN candidate.artifact_id_text::uuid
            END AS artifact_id
        ) parsed_id
        WHERE parsed_id.artifact_id IS NOT NULL
    ) parsed
    JOIN model_artifact a ON a.id = parsed.artifact_id
    WHERE j.job_type = 'EVALUATE'
      AND j.status IN ('SUCCEEDED', 'FAILED', 'CANCELLED')
)
INSERT INTO evaluation_run (id, artifact_id, dataset_id, job_id, config_json, metrics_json, output_path, status, created_at)
SELECT gen_random_uuid(),
       source.artifact_id,
       dataset.id,
       source.job_id,
       CASE WHEN jsonb_typeof(source.result_json -> 'config') = 'object'
            THEN source.config_json || jsonb_build_object('effectiveConfig', source.result_json -> 'config')
            ELSE source.config_json END,
       CASE WHEN jsonb_typeof(source.result_json -> 'models') = 'object'
                 AND source.result_json -> 'models' ? source.artifact_id::text
            THEN NULLIF(source.result_json -> 'models' -> source.artifact_id::text, '{}'::jsonb)
            ELSE NULLIF(source.result_json, '{}'::jsonb) END,
       source.result_json ->> 'samples_file',
       source.status,
       COALESCE(source.finished_at, source.created_at)
FROM evaluation_artifacts source
LEFT JOIN dataset ON dataset.storage_path = COALESCE(
    source.config_json ->> 'datasetPath', source.config_json ->> 'dataset_path',
    source.result_json -> 'dataset' ->> 'path'
)
WHERE NOT EXISTS (
    SELECT 1 FROM evaluation_run existing
    WHERE existing.job_id = source.job_id AND existing.artifact_id = source.artifact_id
)
ON CONFLICT DO NOTHING;

WITH benchmark_jobs AS (
    SELECT j.*,
           CASE
               WHEN COALESCE(j.config_json ->> 'artifactId', j.input_artifact_id::text)
                    ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
               THEN COALESCE(j.config_json ->> 'artifactId', j.input_artifact_id::text)::uuid
           END AS resolved_artifact_id
    FROM job j
    WHERE j.job_type = 'BENCHMARK'
      AND j.status IN ('SUCCEEDED', 'FAILED', 'CANCELLED')
)
INSERT INTO benchmark_run (id, artifact_id, job_id, runtime, model_identifier, config_json, metrics_json, status, created_at)
SELECT gen_random_uuid(),
       artifact.id,
       source.id,
       source.engine_id,
       COALESCE(source.config_json ->> 'model', artifact.display_name),
       source.config_json,
       NULLIF(source.result_json, '{}'::jsonb),
       source.status,
       COALESCE(source.finished_at, source.created_at)
FROM benchmark_jobs source
LEFT JOIN model_artifact artifact ON artifact.id = source.resolved_artifact_id
WHERE NOT EXISTS (SELECT 1 FROM benchmark_run existing WHERE existing.job_id = source.id)
ON CONFLICT DO NOTHING;
