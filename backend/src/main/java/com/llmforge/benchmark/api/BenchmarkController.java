package com.llmforge.benchmark.api;

import java.util.Locale;
import java.util.Map;
import java.util.UUID;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.api.JobDtos;
import com.llmforge.job.application.JobService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/benchmarks")
public class BenchmarkController {
    private final JobService jobs;
    public BenchmarkController(JobService jobs) { this.jobs = jobs; }

    public record StartRequest(UUID artifactId, @NotBlank String runtime, @NotEmpty Map<String, Object> config) { }

    @PostMapping
    public ResponseEntity<JobDtos.Summary> start(@Valid @RequestBody StartRequest request) {
        String runtime = request.runtime().toLowerCase(Locale.ROOT);
        if (!runtime.equals("ollama") && !runtime.equals("llamacpp")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Runtime must be 'llamacpp' or 'ollama'.");
        }
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(jobs.submitBenchmark(request.artifactId(), runtime.equals("ollama"), request.config()));
    }
}
