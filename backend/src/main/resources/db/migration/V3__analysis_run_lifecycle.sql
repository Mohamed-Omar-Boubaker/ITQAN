-- Connect normalized analysis records to their durable source jobs.
-- Existing rows remain intact; legacy records keep a NULL job_id.
ALTER TABLE evaluation_run
    ADD COLUMN job_id UUID REFERENCES job (id) ON DELETE SET NULL;
CREATE UNIQUE INDEX uq_eval_job_artifact ON evaluation_run (job_id, artifact_id) WHERE job_id IS NOT NULL;
CREATE INDEX ix_eval_job ON evaluation_run (job_id);

ALTER TABLE benchmark_run ALTER COLUMN artifact_id DROP NOT NULL;
ALTER TABLE benchmark_run
    ADD COLUMN job_id UUID REFERENCES job (id) ON DELETE SET NULL,
    ADD COLUMN runtime VARCHAR(32),
    ADD COLUMN model_identifier VARCHAR(512);
CREATE UNIQUE INDEX uq_benchmark_job ON benchmark_run (job_id) WHERE job_id IS NOT NULL;
CREATE INDEX ix_benchmark_job ON benchmark_run (job_id);
