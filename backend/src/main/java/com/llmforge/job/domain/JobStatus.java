package com.llmforge.job.domain;

public enum JobStatus {
    QUEUED, VALIDATING, RUNNING, CANCELLING, CANCELLED, SUCCEEDED, FAILED;

    public boolean terminal() { return this == CANCELLED || this == SUCCEEDED || this == FAILED; }
}
