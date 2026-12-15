package com.llmforge.evaluation.application;

import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.llmforge.evaluation.domain.Dataset;
import com.llmforge.evaluation.domain.EvaluationRun;
import com.llmforge.evaluation.infrastructure.DatasetRepository;
import com.llmforge.evaluation.infrastructure.EvaluationRunRepository;
import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobType;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EvaluationService {
    private final EvaluationRunRepository runs;
    private final DatasetRepository datasets;
    private final ModelArtifactRepository artifacts;
    private final Path dataRoot;

    public EvaluationService(EvaluationRunRepository runs, DatasetRepository datasets,
                             ModelArtifactRepository artifacts,
                             @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.runs = runs; this.datasets = datasets;
        this.artifacts = artifacts;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory).toAbsolutePath().normalize();
    }

    @Transactional
    public void recordTerminalJob(Job job) {
        if (job.getType() != JobType.EVALUATE || runs.existsByJob_Id(job.getId())) return;
        Map<String, Object> jobConfig = job.getConfig() == null ? Map.of() : job.getConfig();
        Map<String, Object> result = job.getResult() == null ? Map.of() : job.getResult();
        Map<String, Object> config = new LinkedHashMap<>(jobConfig);
        Object resultConfig = result.get("config");
        if (resultConfig instanceof Map<?, ?> map) config.put("effectiveConfig", stringMap(map));
        Dataset dataset = resolveDataset(jobConfig, result);
        String outputPath = result.get("samples_file") instanceof String value ? value : null;
        Map<String, Object> summaries = stringMap(result.get("models"));

        List<UUID> artifactIds = artifactIds(job, jobConfig);
        for (UUID artifactId : artifactIds) {
            ModelArtifact artifact = artifacts.findById(artifactId)
                    .orElseThrow(() -> new IllegalStateException("Evaluation artifact disappeared before run history was recorded."));
            Map<String, Object> metric = summaries.isEmpty() ? result : stringMap(summaries.get(artifactId.toString()));
            runs.save(EvaluationRun.completed(job, artifact, dataset, config, metric.isEmpty() ? null : metric, outputPath));
        }
    }

    private Dataset resolveDataset(Map<String, Object> config, Map<String, Object> result) {
        if (dataRoot == null) return null;
        Object raw = config.getOrDefault("datasetPath", config.get("dataset_path"));
        String path = raw instanceof String value ? value : null;
        if (path == null || path.isBlank()) {
            Map<String, Object> details = stringMap(result.get("dataset"));
            raw = details.get("path");
            if (!(raw instanceof String)) return null;
            path = String.valueOf(raw);
            try {
                Path absolute = Path.of(path).toRealPath();
                if (!absolute.startsWith(dataRoot.toRealPath())) return null;
                return datasets.findByStoragePath(absolute.toString()).orElse(null);
            } catch (Exception ignored) { return null; }
        }
        try {
            Path candidate = Path.of(path);
            Path absolute = (candidate.isAbsolute() ? candidate : dataRoot.resolve(candidate)).toRealPath();
            if (!absolute.startsWith(dataRoot.toRealPath())) return null;
            return datasets.findByStoragePath(absolute.toString()).orElse(null);
        } catch (Exception ignored) { return null; }
    }

    private static List<UUID> artifactIds(Job job, Map<String, Object> config) {
        Object value = config.get("artifactIds");
        if (value instanceof List<?> list && !list.isEmpty()) {
            return list.stream().map(String::valueOf).map(UUID::fromString).distinct().toList();
        }
        Object artifactId = config.get("artifactId");
        if (artifactId instanceof String id) return List.of(UUID.fromString(id));
        if (job.getInputArtifact() != null) return List.of(job.getInputArtifact().getId());
        throw new IllegalStateException("Evaluation job has no artifact identity to record.");
    }

    private static Map<String, Object> stringMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) return Map.of();
        Map<String, Object> result = new LinkedHashMap<>();
        map.forEach((key, item) -> result.put(String.valueOf(key), item));
        return result;
    }
}
