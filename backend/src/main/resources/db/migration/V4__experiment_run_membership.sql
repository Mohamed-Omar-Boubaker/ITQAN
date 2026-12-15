-- Experiments group independently owned completed analysis jobs.
CREATE TABLE experiment_job (
    experiment_id UUID NOT NULL REFERENCES experiment (id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES job (id) ON DELETE RESTRICT,
    PRIMARY KEY (experiment_id, job_id)
);
CREATE INDEX ix_experiment_job_job ON experiment_job (job_id);
