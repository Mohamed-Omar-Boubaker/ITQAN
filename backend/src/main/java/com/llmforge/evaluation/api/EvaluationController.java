package com.llmforge.evaluation.api;

import java.util.Map;
import java.util.List;
import java.util.UUID;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.api.JobDtos;
import com.llmforge.job.application.JobService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/evaluations")
public class EvaluationController {
    private final JobService jobs;
    public EvaluationController(JobService jobs) { this.jobs = jobs; }

    public record PerplexityRequest(@NotNull UUID artifactId, @NotEmpty Map<String, Object> config) { }
    public record GenerationRequest(@NotNull @Size(min = 2, max = 4) List<UUID> artifactIds,
                                    @NotBlank String datasetPath, @NotEmpty Map<String, Object> config) { }

    @PostMapping("/perplexity")
    public ResponseEntity<JobDtos.Summary> perplexity(@Valid @RequestBody PerplexityRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(jobs.submitPerplexity(request.artifactId(), request.config()));
    }

    @PostMapping("/generation/validate")
    public JsonNode validateGeneration(@Valid @RequestBody GenerationRequest request) {
        return jobs.validateGenerationEvaluation(request.artifactIds(), request.datasetPath(), request.config());
    }

    @PostMapping("/generation")
    public ResponseEntity<JobDtos.Summary> generation(@Valid @RequestBody GenerationRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(jobs.submitGenerationEvaluation(
                request.artifactIds(), request.datasetPath(), request.config()));
    }
}
