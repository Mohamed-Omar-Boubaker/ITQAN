-- LLMForge core schema. Model binaries stay on disk; only metadata lives here.

CREATE TABLE model_artifact (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name         VARCHAR(255) NOT NULL,
    source_type          VARCHAR(20)  NOT NULL CHECK (source_type IN ('LOCAL', 'HUGGING_FACE', 'OLLAMA')),
    source_identifier    VARCHAR(1024),
    format               VARCHAR(20)  NOT NULL CHECK (format IN ('GGUF','SAFETENSORS','PYTORCH_BIN','ONNX','GPTQ','AWQ','EXL2','UNKNOWN')),
    architecture         VARCHAR(128),
    parameter_count      BIGINT CHECK (parameter_count IS NULL OR parameter_count >= 0),
    file_size_bytes      BIGINT NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
    quantization         VARCHAR(32),
    checksum             VARCHAR(128),
    storage_path         VARCHAR(2048) NOT NULL,
    status               VARCHAR(20)  NOT NULL CHECK (status IN ('IMPORTING','READY','FAILED','DELETING')),
    kind                 VARCHAR(20)  NOT NULL DEFAULT 'ORIGINAL' CHECK (kind IN ('ORIGINAL','CONVERTED','OPTIMIZED')),
    parent_artifact_id   UUID REFERENCES model_artifact (id) ON DELETE RESTRICT,
    metadata_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    version              BIGINT NOT NULL DEFAULT 0,          -- optimistic locking
    CONSTRAINT uq_artifact_storage_path UNIQUE (storage_path),
    CONSTRAINT ck_not_own_parent CHECK (parent_artifact_id IS NULL OR parent_artifact_id <> id)
);
CREATE INDEX ix_artifact_parent ON model_artifact (parent_artifact_id);
CREATE INDEX ix_artifact_format_status ON model_artifact (format, status);
CREATE INDEX ix_artifact_kind ON model_artifact (kind);

CREATE TABLE model_file (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id    UUID NOT NULL REFERENCES model_artifact (id) ON DELETE CASCADE,
    relative_path  VARCHAR(1024) NOT NULL,
    file_size      BIGINT NOT NULL CHECK (file_size >= 0),
    checksum       VARCHAR(128),
    shard_index    INTEGER CHECK (shard_index IS NULL OR shard_index >= 1),
    shard_count    INTEGER CHECK (shard_count IS NULL OR shard_count >= 1),
    CONSTRAINT uq_file_path UNIQUE (artifact_id, relative_path)
);
CREATE INDEX ix_file_artifact ON model_file (artifact_id);

CREATE TABLE optimization_profile (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name         VARCHAR(255) NOT NULL UNIQUE,
    engine       VARCHAR(64)  NOT NULL,
    operation    VARCHAR(64)  NOT NULL,
    config_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    version      BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE job (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_type            VARCHAR(32) NOT NULL CHECK (job_type IN
                          ('IMPORT','QUANTIZE','CONVERT','COPY','OPTIMIZE','EVALUATE','BENCHMARK','OLLAMA_PULL','OLLAMA_CREATE','HF_DOWNLOAD')),
    status              VARCHAR(16) NOT NULL CHECK (status IN
                          ('QUEUED','VALIDATING','RUNNING','CANCELLING','CANCELLED','SUCCEEDED','FAILED')),
    progress            NUMERIC(5,2) CHECK (progress IS NULL OR (progress >= 0 AND progress <= 100)),  -- NULL = indeterminate
    stage               VARCHAR(255),
    engine_id           VARCHAR(64),
    operation_id        VARCHAR(64),
    input_artifact_id   UUID REFERENCES model_artifact (id) ON DELETE RESTRICT,
    output_artifact_id  UUID REFERENCES model_artifact (id) ON DELETE SET NULL,
    config_json         JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_json         JSONB,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at          TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ,
    error_code          VARCHAR(64),
    error_message       TEXT,
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_finished_after_started CHECK (finished_at IS NULL OR started_at IS NULL OR finished_at >= started_at)
);
CREATE INDEX ix_job_status ON job (status);
CREATE INDEX ix_job_created ON job (created_at DESC);
CREATE INDEX ix_job_input ON job (input_artifact_id);

CREATE TABLE job_log (
    id         BIGSERIAL PRIMARY KEY,
    job_id     UUID NOT NULL REFERENCES job (id) ON DELETE CASCADE,
    "timestamp" TIMESTAMPTZ NOT NULL DEFAULT now(),
    level      VARCHAR(8) NOT NULL CHECK (level IN ('DEBUG','INFO','WARN','ERROR')),
    message    TEXT NOT NULL
);
CREATE INDEX ix_job_log_job ON job_log (job_id, id);

CREATE TABLE dataset (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          VARCHAR(255) NOT NULL,
    format        VARCHAR(32)  NOT NULL,
    storage_path  VARCHAR(2048) NOT NULL UNIQUE,
    checksum      VARCHAR(128),
    task_type     VARCHAR(32)  NOT NULL,
    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evaluation_run (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id  UUID NOT NULL REFERENCES model_artifact (id) ON DELETE RESTRICT,
    dataset_id   UUID REFERENCES dataset (id) ON DELETE SET NULL,
    config_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    metrics_json JSONB,
    output_path  VARCHAR(2048),
    status       VARCHAR(16) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_eval_artifact ON evaluation_run (artifact_id);

CREATE TABLE benchmark_run (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id  UUID NOT NULL REFERENCES model_artifact (id) ON DELETE RESTRICT,
    config_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
    metrics_json JSONB,
    status       VARCHAR(16) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_bench_artifact ON benchmark_run (artifact_id);

CREATE TABLE experiment (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name       VARCHAR(255) NOT NULL,
    notes      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    version    BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE experiment_artifact (
    experiment_id UUID NOT NULL REFERENCES experiment (id) ON DELETE CASCADE,
    artifact_id   UUID NOT NULL REFERENCES model_artifact (id) ON DELETE RESTRICT,
    role          VARCHAR(32) NOT NULL DEFAULT 'CANDIDATE',
    PRIMARY KEY (experiment_id, artifact_id)
);

CREATE TABLE application_setting (
    key        VARCHAR(128) PRIMARY KEY,
    value_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
