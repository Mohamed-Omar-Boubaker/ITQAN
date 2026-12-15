package com.llmforge.optimization.domain;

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
import jakarta.persistence.Version;

@Entity
@Table(name = "optimization_profile")
public class OptimizationProfile {
    @Id private UUID id;
    @Column(nullable = false, unique = true, length = 255) private String name;
    @Column(nullable = false, length = 64) private String engine;
    @Column(nullable = false, length = 64) private String operation;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "config_json", nullable = false, columnDefinition = "jsonb") private Map<String, Object> config = new HashMap<>();
    @Column(name = "created_at", nullable = false) private Instant createdAt;
    @Version @Column(nullable = false) private long version;

    protected OptimizationProfile() { }

    public static OptimizationProfile create(String name, String engine, String operation, Map<String, Object> config) {
        OptimizationProfile profile = new OptimizationProfile();
        profile.id = UUID.randomUUID(); profile.name = name; profile.engine = engine; profile.operation = operation;
        profile.config = config == null ? new HashMap<>() : new HashMap<>(config); profile.createdAt = Instant.now();
        return profile;
    }
    public void rename(String name) { this.name = name; }
    public void replace(String name, String engine, String operation, Map<String, Object> config) {
        this.name = name; this.engine = engine; this.operation = operation;
        this.config = config == null ? new HashMap<>() : new HashMap<>(config);
    }
    @PrePersist void beforeInsert() { if (id == null) id = UUID.randomUUID(); if (createdAt == null) createdAt = Instant.now(); }
    public UUID getId() { return id; }
    public String getName() { return name; }
    public String getEngine() { return engine; }
    public String getOperation() { return operation; }
    public Map<String, Object> getConfig() { return config; }
    public Instant getCreatedAt() { return createdAt; }
}
