package com.llmforge.analytics.api;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public final class ExperimentDtos {
    private ExperimentDtos() { }

    public record ArtifactRoleRequest(@NotNull UUID artifactId,
                                      @NotBlank @Pattern(regexp = "BASELINE|CANDIDATE|REFERENCE") String role) { }

    public record SaveRequest(@NotBlank @Size(max = 255) String name,
                              @Size(max = 10000) String notes,
                              @NotNull @Size(max = 100) List<@Valid ArtifactRoleRequest> artifacts,
                              @Size(max = 100) List<UUID> jobIds) { }

    public record ArtifactMember(UUID artifactId, String displayName, String format, String kind, String role) { }

    public record Summary(UUID id, String name, String notes, Instant createdAt, long version,
                          List<ArtifactMember> artifacts, List<UUID> jobIds) { }

    public record CompareRequest(@NotNull @Size(min = 2, max = 100) List<@NotNull UUID> jobIds) { }
    public record ExportRequest(@NotNull @Size(min = 2, max = 100) List<@NotNull UUID> jobIds,
                                @NotBlank @Pattern(regexp = "(?i)CSV|JSON") String format) { }
}
