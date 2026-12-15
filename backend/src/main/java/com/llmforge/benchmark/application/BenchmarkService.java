package com.llmforge.benchmark.application;

import java.util.LinkedHashMap;
import java.util.Map;

import com.llmforge.benchmark.domain.BenchmarkRun;
import com.llmforge.benchmark.infrastructure.BenchmarkRunRepository;
import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobType;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BenchmarkService {
    private final BenchmarkRunRepository runs;
    private final ModelArtifactRepository artifacts;

    public BenchmarkService(BenchmarkRunRepository runs, ModelArtifactRepository artifacts) {
        this.runs = runs; this.artifacts = artifacts;
    }

    @Transactional
    public void recordTerminalJob(Job job) {
        if (job.getType() != JobType.BENCHMARK || runs.existsByJob_Id(job.getId())) return;
        Map<String, Object> config = job.getConfig() == null ? Map.of() : new LinkedHashMap<>(job.getConfig());
        Map<String, Object> metrics = job.getResult() == null ? null : new LinkedHashMap<>(job.getResult());
        ModelArtifact artifact = job.getInputArtifact() == null ? null : artifacts.findById(job.getInputArtifact().getId()).orElse(null);
        String model = config.get("model") instanceof String value ? value
                : artifact == null ? null : artifact.getDisplayName();
        runs.save(BenchmarkRun.completed(job, artifact, job.getEngineId(), model, config, metrics));
    }
}
