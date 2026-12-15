package com.llmforge.analytics.api;

import java.util.List;
import java.util.UUID;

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

import com.llmforge.analytics.application.ExperimentService;
import com.llmforge.analytics.application.ExportService;
import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.api.JobDtos;
import jakarta.validation.Valid;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/experiments")
public class ExperimentController {
    private final ExperimentService experiments;
    private final ExportService exports;

    public ExperimentController(ExperimentService experiments, ExportService exports) { this.experiments = experiments; this.exports = exports; }

    @GetMapping
    public List<ExperimentDtos.Summary> list() { return experiments.list(); }

    @GetMapping("/{id}")
    public ExperimentDtos.Summary get(@PathVariable UUID id) { return experiments.get(id); }

    @GetMapping("/{id}/jobs")
    public List<JobDtos.Summary> linkedJobs(@PathVariable UUID id) { return experiments.linkedJobs(id); }

    @PostMapping
    public ResponseEntity<ExperimentDtos.Summary> create(@Valid @RequestBody ExperimentDtos.SaveRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(experiments.create(request));
    }

    @PutMapping("/{id}")
    public ExperimentDtos.Summary update(@PathVariable UUID id, @Valid @RequestBody ExperimentDtos.SaveRequest request) {
        return experiments.update(id, request);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable UUID id) {
        experiments.delete(id);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/compare")
    public List<ExportService.CompareRun> compare(@Valid @RequestBody ExperimentDtos.CompareRequest request) {
        return exports.compare(request.jobIds());
    }

    @PostMapping("/compare/export")
    public ResponseEntity<byte[]> export(@Valid @RequestBody ExperimentDtos.ExportRequest request) {
        return exports.export(request.jobIds(), request.format());
    }
}
