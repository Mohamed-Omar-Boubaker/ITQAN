package com.llmforge.job.api;

import java.util.List;
import java.util.UUID;
import java.nio.file.Files;
import java.nio.file.Path;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.application.JobService;
import jakarta.validation.Valid;
import org.springframework.core.io.InputStreamResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/jobs")
public class JobController {
    private final JobService jobs;

    public JobController(JobService jobs) { this.jobs = jobs; }

    @GetMapping
    public List<JobDtos.Summary> list() { return jobs.list(); }

    @GetMapping("/history")
    public JobDtos.Page history(@RequestParam(defaultValue = "0") int page,
                                @RequestParam(defaultValue = "50") int size) {
        return jobs.page(page, size);
    }

    @DeleteMapping("/history")
    public ResponseEntity<Void> deleteHistory(@RequestBody List<UUID> ids) {
        jobs.deleteHistory(ids);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/optimizations")
    public ResponseEntity<JobDtos.Summary> startOptimization(@Valid @RequestBody JobDtos.StartOptimizationRequest request) {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(jobs.submitOptimization(request));
    }

    @GetMapping("/{id}")
    public JobDtos.Summary get(@PathVariable UUID id) { return jobs.get(id); }

    @PostMapping("/{id}/cancel")
    public JobDtos.Summary cancel(@PathVariable UUID id) { return jobs.cancel(id); }

    @PostMapping("/{id}/retry")
    public ResponseEntity<JobDtos.Summary> retry(@PathVariable UUID id) {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(jobs.retry(id));
    }

    @GetMapping("/{id}/logs")
    public JsonNode logs(@PathVariable UUID id, @RequestParam(defaultValue = "0") int after,
                         @RequestParam(defaultValue = "100") int limit) { return jobs.logs(id, after, limit); }

    @GetMapping(value = "/{id}/samples", produces = "application/x-ndjson")
    public ResponseEntity<InputStreamResource> samples(@PathVariable UUID id) throws java.io.IOException {
        Path path = jobs.evaluationSamples(id);
        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType("application/x-ndjson"))
                .contentLength(Files.size(path))
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"evaluation-samples.jsonl\"")
                .body(new InputStreamResource(Files.newInputStream(path)));
    }
}
