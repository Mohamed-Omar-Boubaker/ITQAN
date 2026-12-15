ALTER TABLE job
    ADD COLUMN retry_of_job_id UUID NULL REFERENCES job(id) ON DELETE SET NULL;

CREATE INDEX idx_job_retry_of_job_id ON job(retry_of_job_id);
