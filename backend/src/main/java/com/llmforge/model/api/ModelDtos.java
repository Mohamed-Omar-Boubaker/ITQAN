package com.llmforge.model.api;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.llmforge.model.domain.ModelArtifact;
import jakarta.validation.constraints.NotBlank;

public final class ModelDtos {
    private ModelDtos() { }
    public record LocalImportRequest(@NotBlank String path, String displayName) { }

    public record Summary(UUID id, String displayName, String format, String architecture,
                          Long parameterCount, long fileSizeBytes, String quantization,
                          String kind, String status, String sourceType) {
        public static Summary from(ModelArtifact artifact) {
            return new Summary(artifact.getId(), artifact.getDisplayName(), artifact.getFormat().name(),
                    artifact.getArchitecture(), artifact.getParameterCount(), artifact.getFileSizeBytes(),
                    artifact.getQuantization(), artifact.getKind(), artifact.getStatus().name(),
                    artifact.getSourceType().name());
        }
    }

    public record FileSummary(String relativePath, long fileSize, String checksum,
                              Integer shardIndex, Integer shardCount) { }

    public record LineageNode(UUID id, String displayName, UUID parentArtifactId, String kind,
                              String format, String quantization, Instant createdAt) {
        public static LineageNode from(ModelArtifact artifact) {
            return new LineageNode(artifact.getId(), artifact.getDisplayName(),
                    artifact.getParentArtifact() == null ? null : artifact.getParentArtifact().getId(),
                    artifact.getKind(), artifact.getFormat().name(), artifact.getQuantization(), artifact.getCreatedAt());
        }
    }

    public record Details(UUID id, String displayName, String format, String architecture,
                          Long parameterCount, long fileSizeBytes, String quantization, String checksum,
                          String kind, String status, String sourceType, String sourceIdentifier,
                          String storagePath, UUID parentArtifactId, Instant createdAt,
                          Map<String, Object> metadata, List<FileSummary> files) {
        public static Details from(ModelArtifact artifact) {
            return new Details(artifact.getId(), artifact.getDisplayName(), artifact.getFormat().name(),
                    artifact.getArchitecture(), artifact.getParameterCount(), artifact.getFileSizeBytes(),
                    artifact.getQuantization(), artifact.getChecksum(), artifact.getKind(),
                    artifact.getStatus().name(), artifact.getSourceType().name(), artifact.getSourceIdentifier(),
                    artifact.getStoragePath(), artifact.getParentArtifact() == null ? null : artifact.getParentArtifact().getId(),
                    artifact.getCreatedAt(), artifact.getMetadata(), artifact.getFiles().stream()
                            .map(file -> new FileSummary(file.getRelativePath(), file.getFileSize(),
                                    file.getChecksum(), file.getShardIndex(), file.getShardCount())).toList());
        }
    }
}

