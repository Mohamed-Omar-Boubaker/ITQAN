package com.llmforge.analytics.domain;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;

import com.llmforge.job.domain.Job;
import com.llmforge.model.domain.ModelArtifact;
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.JoinTable;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "experiment")
public class Experiment {
    @Id
    private UUID id;

    @Column(nullable = false, length = 255)
    private String name;

    @Column(columnDefinition = "text")
    private String notes;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    @Column(nullable = false)
    private long version;

    @OneToMany(mappedBy = "experiment", cascade = CascadeType.ALL, orphanRemoval = true, fetch = FetchType.LAZY)
    private List<ExperimentArtifact> artifacts = new ArrayList<>();

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(name = "experiment_job", joinColumns = @JoinColumn(name = "experiment_id"),
            inverseJoinColumns = @JoinColumn(name = "job_id"))
    private Set<Job> jobs = new LinkedHashSet<>();

    protected Experiment() { }

    public static Experiment create(String name, String notes) {
        Experiment experiment = new Experiment();
        experiment.id = UUID.randomUUID();
        experiment.name = name;
        experiment.notes = notes;
        experiment.createdAt = Instant.now();
        return experiment;
    }

    public void update(String name, String notes) {
        this.name = name;
        this.notes = notes;
    }

    public void replaceArtifacts(Map<UUID, ModelArtifact> requested, Map<UUID, String> roles) {
        artifacts.removeIf(link -> !requested.containsKey(link.getArtifact().getId()));
        Map<UUID, ExperimentArtifact> existing = new LinkedHashMap<>();
        for (ExperimentArtifact link : artifacts) existing.put(link.getArtifact().getId(), link);
        requested.forEach((artifactId, artifact) -> {
            ExperimentArtifact link = existing.get(artifactId);
            if (link == null) artifacts.add(new ExperimentArtifact(this, artifact, roles.get(artifactId)));
            else link.setRole(roles.get(artifactId));
        });
    }

    public void replaceJobs(Collection<Job> requested) {
        jobs.clear();
        jobs.addAll(requested);
    }

    @PrePersist
    void beforeInsert() {
        if (id == null) id = UUID.randomUUID();
        if (createdAt == null) createdAt = Instant.now();
    }

    public UUID getId() { return id; }
    public String getName() { return name; }
    public String getNotes() { return notes; }
    public Instant getCreatedAt() { return createdAt; }
    public long getVersion() { return version; }
    public Collection<ExperimentArtifact> getArtifacts() { return List.copyOf(artifacts); }
    public Collection<Job> getJobs() { return List.copyOf(jobs); }
}
