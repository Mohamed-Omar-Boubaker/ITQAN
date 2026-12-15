ALTER TABLE job
    ADD COLUMN engine_log_cursor INTEGER NOT NULL DEFAULT 0 CHECK (engine_log_cursor >= 0);
