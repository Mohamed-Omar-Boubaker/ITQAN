package com.llmforge.job.domain;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "job_log")
public class JobLog {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) private Long id;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "job_id", nullable = false) private Job job;
    @Column(name = "\"timestamp\"", nullable = false) private Instant timestamp;
    @Column(nullable = false, length = 8) private String level;
    @Column(nullable = false, columnDefinition = "text") private String message;

    protected JobLog() { }

    public static JobLog fromEngine(Job job, Instant timestamp, String level, String message) {
        JobLog entry = new JobLog();
        entry.job = job;
        entry.timestamp = timestamp == null ? Instant.now() : timestamp;
        String normalized = level == null ? "INFO" : level.toUpperCase(java.util.Locale.ROOT);
        entry.level = switch (normalized) {
            case "DEBUG", "INFO", "WARN", "ERROR" -> normalized;
            default -> "INFO";
        };
        entry.message = message == null ? "" : message;
        return entry;
    }

    public Long getId() { return id; }
    public Instant getTimestamp() { return timestamp; }
    public String getLevel() { return level; }
    public String getMessage() { return message; }
}
