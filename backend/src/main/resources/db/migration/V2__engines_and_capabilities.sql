-- Multi-format / multi-engine support: detected engines and per-artifact capability snapshots.

ALTER TABLE model_artifact ADD COLUMN produced_by_job_id UUID REFERENCES job (id) ON DELETE SET NULL;
ALTER TABLE model_artifact ADD COLUMN complete BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE model_artifact ADD COLUMN findings_json JSONB NOT NULL DEFAULT '[]'::jsonb;

-- What each engine reported when last detected (never assumed).
CREATE TABLE engine_status (
    engine_id    VARCHAR(64) PRIMARY KEY,
    display_name VARCHAR(128) NOT NULL,
    installed    BOOLEAN NOT NULL,
    implemented  BOOLEAN NOT NULL,
    version      VARCHAR(128),
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    detected_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Compatibility matrix snapshot per artifact, kept so the UI can show what was offered at decision time.
CREATE TABLE capability_snapshot (
    id             BIGSERIAL PRIMARY KEY,
    artifact_id    UUID NOT NULL REFERENCES model_artifact (id) ON DELETE CASCADE,
    engine_id      VARCHAR(64) NOT NULL,
    operation_id   VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL CHECK (status IN ('AVAILABLE','AVAILABLE_WITH_WARNINGS','UNAVAILABLE')),
    reasons_json   JSONB NOT NULL DEFAULT '[]'::jsonb,
    warnings_json  JSONB NOT NULL DEFAULT '[]'::jsonb,
    engine_version VARCHAR(128),
    generated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_snapshot UNIQUE (artifact_id, engine_id, operation_id)
);
CREATE INDEX ix_snapshot_artifact ON capability_snapshot (artifact_id);
