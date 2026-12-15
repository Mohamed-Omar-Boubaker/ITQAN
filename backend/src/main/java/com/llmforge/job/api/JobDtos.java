package com.llmforge.job.api;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.List;
import java.util.UUID;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import com.llmforge.job.domain.Job;

public final class JobDtos {
    private JobDtos() { }

    public record StartOptimizationRequest(@NotNull UUID artifactId, @NotBlank String engineId,
                                           @NotBlank String operationId, Map<String, Object> config,
                                           @NotBlank String filename, boolean keepIntermediates) { }

    public record Summary(UUID id, String jobType, String status, BigDecimal progress, String stage,
                          String engineId, String operationId, UUID inputArtifactId, UUID outputArtifactId,
                          UUID retryOfJobId,
                          Instant createdAt, Instant startedAt, Instant finishedAt,
                          String errorCode, String errorMessage, Map<String, Object> result) {
        public static Summary from(Job job) {
            return new Summary(job.getId(), job.getType().name(), job.getStatus().name(), job.getProgress(),
                    job.getStage(), job.getEngineId(), job.getOperationId(),
                    job.getInputArtifact() == null ? null : job.getInputArtifact().getId(),
                    job.getOutputArtifact() == null ? null : job.getOutputArtifact().getId(),
                    job.getRetryOf() == null ? null : job.getRetryOf().getId(),
                    job.getCreatedAt(), job.getStartedAt(), job.getFinishedAt(), job.getErrorCode(),
                    job.getErrorMessage(), job.getResult());
        }
    }

    public record Page(List<Summary> content, long totalElements, int totalPages, int page, int size) { }
}

