package com.llmforge.optimization.api;

import java.util.Map;
import java.util.UUID;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public final class OptimizationDtos {
    private OptimizationDtos() { }

    public record ValidateRequest(@NotNull UUID artifactId, @NotBlank String engineId,
                                  @NotBlank String operationId, Map<String, Object> config,
                                  @NotNull OutputRequest output) { }

    public record OutputRequest(@NotBlank String filename, boolean overwrite) { }
}
