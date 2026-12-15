package com.llmforge.job.domain;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import com.llmforge.model.domain.ModelArtifact;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "job")
public class Job {
    @Id private UUID id;
    @Enumerated(EnumType.STRING) @Column(name = "job_type", nullable = false, length = 32) private JobType type;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 16) private JobStatus status;
    @Column(precision = 5, scale = 2) private BigDecimal progress;
    @Column(length = 255) private String stage;
    @Column(name = "engine_id", length = 64) private String engineId;
    @Column(name = "operation_id", length = 64) private String operationId;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "input_artifact_id") private ModelArtifact inputArtifact;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "output_artifact_id") private ModelArtifact outputArtifact;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "retry_of_job_id") private Job retryOf;
    @Column(name = "engine_log_cursor", nullable = false) private int engineLogCursor;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "config_json", nullable = false, columnDefinition = "jsonb") private Map<String, Object> config = new HashMap<>();
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "result_json", columnDefinition = "jsonb") private Map<String, Object> result;
    @Column(name = "created_at", nullable = false) private Instant createdAt;
    @Column(name = "started_at") private Instant startedAt;
    @Column(name = "finished_at") private Instant finishedAt;
    @Column(name = "error_code", length = 64) private String errorCode;
    @Column(name = "error_message", columnDefinition = "text") private String errorMessage;
    @Version @Column(nullable = false) private long version;

    protected Job() { }

    public static Job queued(UUID id, JobType type, ModelArtifact input, String engineId, String operationId,
                             Map<String, Object> config) {
        Job job = new Job();
        job.id = id;
        job.type = type;
        job.status = JobStatus.QUEUED;
        job.progress = BigDecimal.ZERO;
        job.stage = "Queued";
        job.inputArtifact = input;
        job.engineId = engineId;
        job.operationId = operationId;
        job.config = config == null ? new HashMap<>() : new HashMap<>(config);
        job.createdAt = Instant.now();
        return job;
    }

    @PrePersist void beforeInsert() { if (id == null) id = UUID.randomUUID(); if (createdAt == null) createdAt = Instant.now(); }
    public void sync(JobStatus status, BigDecimal progress, String stage, Instant startedAt, Instant finishedAt,
                     String errorCode, String errorMessage, Map<String, Object> result) {
        if (this.status != null && this.status.terminal()) return;
        this.status = status; this.progress = progress; this.stage = stage;
        if (startedAt != null) this.startedAt = startedAt;
        if (finishedAt != null) this.finishedAt = finishedAt;
        this.errorCode = errorCode; this.errorMessage = errorMessage; this.result = result;
    }
    public void setOutputArtifact(ModelArtifact artifact) { this.outputArtifact = artifact; }
    public void setRetryOf(Job original) { this.retryOf = original; }
    public void setEngineLogCursor(int value) { this.engineLogCursor = Math.max(0, value); }
    public void failArtifactRegistration(Instant finishedAt) {
        this.status = JobStatus.FAILED;
        this.stage = "Output registration failed";
        this.errorCode = "ARTIFACT_REGISTRATION_FAILED";
        this.errorMessage = "The completed output failed registry verification and was discarded.";
        this.finishedAt = finishedAt;
    }
    public UUID getId() { return id; }
    public JobType getType() { return type; }
    public JobStatus getStatus() { return status; }
    public BigDecimal getProgress() { return progress; }
    public String getStage() { return stage; }
    public String getEngineId() { return engineId; }
    public String getOperationId() { return operationId; }
    public ModelArtifact getInputArtifact() { return inputArtifact; }
    public ModelArtifact getOutputArtifact() { return outputArtifact; }
    public Job getRetryOf() { return retryOf; }
    public int getEngineLogCursor() { return engineLogCursor; }
    public Map<String, Object> getConfig() { return config; }
    public Map<String, Object> getResult() { return result; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getStartedAt() { return startedAt; }
    public Instant getFinishedAt() { return finishedAt; }
    public String getErrorCode() { return errorCode; }
    public String getErrorMessage() { return errorMessage; }
}
