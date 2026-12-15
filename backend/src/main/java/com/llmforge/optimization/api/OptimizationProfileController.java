package com.llmforge.optimization.api;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.optimization.application.OptimizationProfileService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/optimization-profiles")
public class OptimizationProfileController {
    private final OptimizationProfileService profiles;
    public OptimizationProfileController(OptimizationProfileService profiles) { this.profiles = profiles; }

    public record Request(@NotBlank String name, @NotBlank String engine, @NotBlank String operation,
                          @NotNull Map<String, Object> config) { }
    public record Response(UUID id, String name, String engine, String operation, Map<String, Object> config, Instant createdAt) { }

    @GetMapping public List<Response> list() { return profiles.list(); }
    @PostMapping public ResponseEntity<Response> create(@Valid @RequestBody Request request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(profiles.create(request));
    }
    @PutMapping("/{id}") public Response update(@PathVariable UUID id, @Valid @RequestBody Request request) { return profiles.update(id, request); }
    @PostMapping("/{id}/duplicate") public ResponseEntity<Response> duplicate(@PathVariable UUID id, @Valid @RequestBody @NotBlank NameRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(profiles.duplicate(id, request.name()));
    }
    @DeleteMapping("/{id}") public ResponseEntity<Void> delete(@PathVariable UUID id) { profiles.delete(id); return ResponseEntity.noContent().build(); }

    public record NameRequest(@NotBlank String name) { }
}
