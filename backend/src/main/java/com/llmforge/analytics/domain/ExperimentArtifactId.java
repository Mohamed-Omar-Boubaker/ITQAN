package com.llmforge.analytics.domain;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class ExperimentArtifactId implements Serializable {
    @Column(name = "experiment_id")
    private UUID experimentId;

    @Column(name = "artifact_id")
    private UUID artifactId;

    protected ExperimentArtifactId() { }

    public ExperimentArtifactId(UUID experimentId, UUID artifactId) {
        this.experimentId = experimentId;
        this.artifactId = artifactId;
    }

    public UUID getExperimentId() { return experimentId; }
    public UUID getArtifactId() { return artifactId; }

    @Override public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ExperimentArtifactId that)) return false;
        return Objects.equals(experimentId, that.experimentId) && Objects.equals(artifactId, that.artifactId);
    }

    @Override public int hashCode() { return Objects.hash(experimentId, artifactId); }
}
