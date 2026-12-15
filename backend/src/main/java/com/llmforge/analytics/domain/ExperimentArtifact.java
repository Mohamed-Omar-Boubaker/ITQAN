package com.llmforge.analytics.domain;

import com.llmforge.model.domain.ModelArtifact;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MapsId;
import jakarta.persistence.Table;
import jakarta.persistence.Column;

@Entity
@Table(name = "experiment_artifact")
public class ExperimentArtifact {
    @EmbeddedId
    private ExperimentArtifactId id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("experimentId")
    @JoinColumn(name = "experiment_id", nullable = false)
    private Experiment experiment;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("artifactId")
    @JoinColumn(name = "artifact_id", nullable = false)
    private ModelArtifact artifact;

    @Column(name = "role", nullable = false, length = 32)
    private String role;

    protected ExperimentArtifact() { }

    ExperimentArtifact(Experiment experiment, ModelArtifact artifact, String role) {
        this.experiment = experiment;
        this.artifact = artifact;
        this.role = role;
        this.id = new ExperimentArtifactId(experiment.getId(), artifact.getId());
    }

    void setRole(String role) { this.role = role; }
    public ExperimentArtifactId getId() { return id; }
    public ModelArtifact getArtifact() { return artifact; }
    public String getRole() { return role; }
}
