package com.llmforge.evaluation.domain;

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
@Table(name = "evaluation_run")
public class EvaluationRun {
    @Id private UUID id;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "artifact_id", nullable = false) private ModelArtifact artifact;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "dataset_id") private Dataset dataset;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "job_id") private Job job;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "config_json", nullable = false, columnDefinition = "jsonb") private Map<String, Object> config = new HashMap<>();
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "metrics_json", columnDefinition = "jsonb") private Map<String, Object> metrics;
    @Column(name = "output_path", length = 2048) private String outputPath;
    @Column(nullable = false, length = 16) private String status;
    @Column(name = "created_at", nullable = false) private Instant createdAt;

    protected EvaluationRun() { }

    public static EvaluationRun completed(Job job, ModelArtifact artifact, Dataset dataset,
                                          Map<String, Object> config, Map<String, Object> metrics,
                                          String outputPath) {
        EvaluationRun run = new EvaluationRun();
        run.id = UUID.randomUUID(); run.job = job; run.artifact = artifact; run.dataset = dataset;
        run.config = config == null ? new HashMap<>() : new HashMap<>(config);
        run.metrics = metrics == null ? null : new HashMap<>(metrics);
        run.outputPath = outputPath; run.status = job.getStatus().name(); run.createdAt = Instant.now();
        return run;
    }

    @PrePersist void beforeInsert() { if (id == null) id = UUID.randomUUID(); if (createdAt == null) createdAt = Instant.now(); }
}
