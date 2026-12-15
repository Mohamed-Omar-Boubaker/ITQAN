package com.llmforge.benchmark.domain;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import com.llmforge.job.domain.Job;
import com.llmforge.model.domain.ModelArtifact;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;

@Entity
@Table(name = "benchmark_run")
public class BenchmarkRun {
    @Id private UUID id;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "artifact_id") private ModelArtifact artifact;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "job_id") private Job job;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "config_json", nullable = false, columnDefinition = "jsonb") private Map<String, Object> config = new HashMap<>();
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "metrics_json", columnDefinition = "jsonb") private Map<String, Object> metrics;
    @Column(nullable = false, length = 16) private String status;
    @Column(length = 32) private String runtime;
    @Column(name = "model_identifier", length = 512) private String modelIdentifier;
    @Column(name = "created_at", nullable = false) private Instant createdAt;

    protected BenchmarkRun() { }

    public static BenchmarkRun completed(Job job, ModelArtifact artifact, String runtime, String modelIdentifier,
                                         Map<String, Object> config, Map<String, Object> metrics) {
        BenchmarkRun run = new BenchmarkRun();
        run.id = UUID.randomUUID(); run.job = job; run.artifact = artifact; run.runtime = runtime;
        run.modelIdentifier = modelIdentifier; run.config = config == null ? new HashMap<>() : new HashMap<>(config);
        run.metrics = metrics == null ? null : new HashMap<>(metrics);
        run.status = job.getStatus().name(); run.createdAt = Instant.now();
        return run;
    }

    @PrePersist void beforeInsert() { if (id == null) id = UUID.randomUUID(); if (createdAt == null) createdAt = Instant.now(); }
}
