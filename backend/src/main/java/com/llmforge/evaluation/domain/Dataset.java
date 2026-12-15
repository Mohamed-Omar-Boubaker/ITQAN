package com.llmforge.evaluation.domain;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;

@Entity
@Table(name = "dataset")
public class Dataset {
    @Id private UUID id;
    @Column(nullable = false, length = 255) private String name;
    @Column(nullable = false, length = 32) private String format;
    @Column(name = "storage_path", nullable = false, unique = true, length = 2048) private String storagePath;
    @Column(length = 128) private String checksum;
    @Column(name = "task_type", nullable = false, length = 32) private String taskType;
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metadata_json", nullable = false, columnDefinition = "jsonb")
    private Map<String, Object> metadata = new HashMap<>();
    @Column(name = "created_at", nullable = false) private Instant createdAt;

    protected Dataset() { }

    public static Dataset discovered(String name, String format, String path, String checksum,
                                     String taskType, Map<String, Object> metadata) {
        Dataset dataset = new Dataset();
        dataset.id = UUID.randomUUID(); dataset.name = name; dataset.format = format;
        dataset.storagePath = path; dataset.checksum = checksum; dataset.taskType = taskType;
        dataset.metadata = metadata == null ? new HashMap<>() : new HashMap<>(metadata);
        dataset.createdAt = Instant.now();
        return dataset;
    }

    public void refresh(String name, String format, String checksum, String taskType, Map<String, Object> metadata) {
        this.name = name; this.format = format; this.checksum = checksum; this.taskType = taskType;
        this.metadata = metadata == null ? new HashMap<>() : new HashMap<>(metadata);
    }

    @PrePersist void beforeInsert() { if (id == null) id = UUID.randomUUID(); if (createdAt == null) createdAt = Instant.now(); }
    public UUID getId() { return id; }
    public String getName() { return name; }
    public String getFormat() { return format; }
    public String getStoragePath() { return storagePath; }
    public String getChecksum() { return checksum; }
    public String getTaskType() { return taskType; }
    public Map<String, Object> getMetadata() { return metadata; }
    public Instant getCreatedAt() { return createdAt; }
}
