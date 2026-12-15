package com.llmforge.model.domain;

import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.PrePersist;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "model_artifact")
public class ModelArtifact {
    @Id
    private UUID id;

    @Column(name = "display_name", nullable = false, length = 255)
    private String displayName;

    @Enumerated(EnumType.STRING)
    @Column(name = "source_type", nullable = false, length = 20)
    private SourceType sourceType;

    @Column(name = "source_identifier", length = 1024)
    private String sourceIdentifier;

    @Enumerated(EnumType.STRING)
    @Column(name = "format", nullable = false, length = 20)
    private ModelFormat format;

    @Column(length = 128)
    private String architecture;

    @Column(name = "parameter_count")
    private Long parameterCount;

    @Column(name = "file_size_bytes", nullable = false)
    private long fileSizeBytes;

    @Column(length = 32)
    private String quantization;

    @Column(length = 128)
    private String checksum;

    @Column(name = "storage_path", nullable = false, unique = true, length = 2048)
    private String storagePath;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ArtifactStatus status;

    @Column(nullable = false, length = 20)
    private String kind = "ORIGINAL";

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "parent_artifact_id")
    private ModelArtifact parentArtifact;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metadata_json", nullable = false, columnDefinition = "jsonb")
    private Map<String, Object> metadata = new HashMap<>();

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    @Column(nullable = false)
    private long version;

    @OneToMany(mappedBy = "artifact", cascade = CascadeType.ALL, orphanRemoval = true)
    private List<ModelFile> files = new ArrayList<>();

    protected ModelArtifact() { }

    public static ModelArtifact local(String displayName, String storagePath, ModelFormat format,
                                      String architecture, Long parameterCount, long fileSizeBytes,
                                      String quantization, String checksum, Map<String, Object> metadata) {
        ModelArtifact artifact = new ModelArtifact();
        artifact.id = UUID.randomUUID();
        artifact.createdAt = Instant.now();
        artifact.displayName = displayName;
        artifact.sourceType = SourceType.LOCAL;
        artifact.sourceIdentifier = storagePath;
        artifact.format = format;
        artifact.architecture = architecture;
        artifact.parameterCount = parameterCount;
        artifact.fileSizeBytes = fileSizeBytes;
        artifact.quantization = quantization;
        artifact.checksum = checksum;
        artifact.storagePath = storagePath;
        artifact.status = ArtifactStatus.READY;
        artifact.kind = "ORIGINAL";
        artifact.metadata = metadata == null ? new HashMap<>() : new HashMap<>(metadata);
        return artifact;
    }

    public static ModelArtifact derived(String displayName, String storagePath, ModelFormat format,
                                        String architecture, Long parameterCount, long fileSizeBytes,
                                        String quantization, String checksum, Map<String, Object> metadata,
                                        String kind, ModelArtifact parent) {
        ModelArtifact artifact = local(displayName, storagePath, format, architecture, parameterCount,
                fileSizeBytes, quantization, checksum, metadata);
        artifact.kind = kind;
        artifact.parentArtifact = parent;
        return artifact;
    }

    public static ModelArtifact fromHub(String displayName, String sourceIdentifier, String storagePath,
                                        ModelFormat format, String architecture, Long parameterCount,
                                        long fileSizeBytes, String quantization, String checksum,
                                        Map<String, Object> metadata) {
        ModelArtifact artifact = local(displayName, storagePath, format, architecture, parameterCount,
                fileSizeBytes, quantization, checksum, metadata);
        artifact.sourceType = SourceType.HUGGING_FACE;
        artifact.sourceIdentifier = sourceIdentifier;
        return artifact;
    }

    public void addFile(ModelFile file) {
        files.add(file);
    }

    @PrePersist
    void beforeInsert() {
        if (id == null) id = UUID.randomUUID();
        if (createdAt == null) createdAt = Instant.now();
        if (metadata == null) metadata = new HashMap<>();
    }

    public UUID getId() { return id; }
    public String getDisplayName() { return displayName; }
    public SourceType getSourceType() { return sourceType; }
    public String getSourceIdentifier() { return sourceIdentifier; }
    public ModelFormat getFormat() { return format; }
    public String getArchitecture() { return architecture; }
    public Long getParameterCount() { return parameterCount; }
    public long getFileSizeBytes() { return fileSizeBytes; }
    public String getQuantization() { return quantization; }
    public String getChecksum() { return checksum; }
    public String getStoragePath() { return storagePath; }
    public ArtifactStatus getStatus() { return status; }
    public String getKind() { return kind; }
    public ModelArtifact getParentArtifact() { return parentArtifact; }
    public Map<String, Object> getMetadata() { return metadata; }
    public Instant getCreatedAt() { return createdAt; }
    public List<ModelFile> getFiles() { return files; }
}
