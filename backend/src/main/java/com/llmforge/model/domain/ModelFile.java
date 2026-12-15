package com.llmforge.model.domain;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "model_file")
public class ModelFile {
    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "artifact_id", nullable = false)
    private ModelArtifact artifact;

    @Column(name = "relative_path", nullable = false, length = 1024)
    private String relativePath;

    @Column(name = "file_size", nullable = false)
    private long fileSize;

    @Column(length = 128)
    private String checksum;

    @Column(name = "shard_index")
    private Integer shardIndex;

    @Column(name = "shard_count")
    private Integer shardCount;

    protected ModelFile() { }

    public static ModelFile of(ModelArtifact artifact, String relativePath, long fileSize,
                               String checksum, Integer shardIndex, Integer shardCount) {
        ModelFile file = new ModelFile();
        file.id = UUID.randomUUID();
        file.artifact = artifact;
        file.relativePath = relativePath;
        file.fileSize = fileSize;
        file.checksum = checksum;
        file.shardIndex = shardIndex;
        file.shardCount = shardCount;
        return file;
    }
    public UUID getId() { return id; }
    public ModelArtifact getArtifact() { return artifact; }
    public String getRelativePath() { return relativePath; }
    public long getFileSize() { return fileSize; }
    public String getChecksum() { return checksum; }
    public Integer getShardIndex() { return shardIndex; }
    public Integer getShardCount() { return shardCount; }
}
