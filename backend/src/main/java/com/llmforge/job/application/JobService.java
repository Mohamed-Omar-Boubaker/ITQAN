package com.llmforge.job.application;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Instant;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.benchmark.application.BenchmarkService;
import com.llmforge.evaluation.application.EvaluationService;
import com.llmforge.job.api.JobDtos;
import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobStatus;
import com.llmforge.job.domain.JobType;
import com.llmforge.job.infrastructure.JobRepository;
import com.llmforge.job.infrastructure.JobLogRepository;
import com.llmforge.job.domain.JobLog;
import com.llmforge.model.application.ModelService;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.domain.ModelFile;
import com.llmforge.model.domain.ModelFormat;
import com.llmforge.model.domain.SourceType;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestClientException;

@Service
public class JobService {
    private final JobRepository jobs;
    private final JobLogRepository jobLogs;
    private final ModelArtifactRepository artifacts;
    private final JobEventPublisher events;
    private final ModelService models;
    private final AiEngineClient engine;
    private final ObjectMapper mapper;
    private final Path dataRoot;
    private final boolean pollingEnabled;
    private final EvaluationService evaluationRuns;
    private final BenchmarkService benchmarkRuns;
    private final Set<UUID> logSyncInProgress = ConcurrentHashMap.newKeySet();

    public JobService(JobRepository jobs, JobLogRepository jobLogs, ModelArtifactRepository artifacts, JobEventPublisher events, ModelService models, AiEngineClient engine, ObjectMapper mapper,
                      EvaluationService evaluationRuns, BenchmarkService benchmarkRuns,
                      @Value("${llmforge.data-dir:}") String dataDirectory,
                      @Value("${llmforge.jobs.poll-enabled:true}") boolean pollingEnabled) {
        this.jobs = jobs; this.jobLogs = jobLogs; this.artifacts = artifacts; this.events = events; this.models = models; this.engine = engine; this.mapper = mapper;
        this.evaluationRuns = evaluationRuns; this.benchmarkRuns = benchmarkRuns;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
        this.pollingEnabled = pollingEnabled;
    }

    @Transactional
    public JobDtos.Summary submitOptimization(JobDtos.StartOptimizationRequest request) {
        ModelArtifact artifact = models.getEntity(request.artifactId());
        Path root = rootReal();
        Path model;
        try { model = Path.of(artifact.getStoragePath()).toRealPath(); }
        catch (IOException ex) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Model path is not available.", ex); }
        if (!model.startsWith(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Model path is outside the configured data directory.");

        Map<String, Object> config = request.config() == null ? Map.of() : request.config();
        Map<String, Object> output = Map.of("dir", "models/optimized", "filename", request.filename(), "overwrite", false);
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("path", root.relativize(model).toString());
        payload.put("engine_id", request.engineId());
        payload.put("operation_id", request.operationId());
        payload.put("config", config);
        payload.put("output", output);
        JsonNode validation = engine.validateOperation(payload);
        if (!validation.path("valid").asBoolean(false)) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,
                    validation.path("errors").toString());
        }
        JsonNode cleanConfig = validation.path("clean_config");
        Map<String, Object> clean = cleanConfig.isObject()
                ? mapper.convertValue(cleanConfig, new TypeReference<>() { }) : config;
        UUID id = UUID.randomUUID();
        Map<String, Object> storedConfig = Map.of("config", clean, "output", output,
                "keepIntermediates", request.keepIntermediates());
        Job job = jobs.save(Job.queued(id, JobType.OPTIMIZE, artifact, request.engineId(), request.operationId(), storedConfig));

        payload.put("config", clean);
        payload.put("job_id", id.toString());
        payload.put("keep_intermediates", request.keepIntermediates());
        try {
            JsonNode accepted = engine.executeOperation(payload);
            if (accepted == null || !id.toString().equals(accepted.path("job_id").asText())) {
                throw new IllegalStateException("AI engine returned an unexpected job identity.");
            }
        } catch (RuntimeException ex) {
            job.sync(JobStatus.FAILED, BigDecimal.ZERO, "Could not start AI engine job", null, Instant.now(),
                    "AI_ENGINE_UNAVAILABLE", "The AI engine could not accept the job.", null);
            jobs.save(job);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "The AI engine could not accept the job.", ex);
        }
        JobDtos.Summary summary = JobDtos.Summary.from(job);
        events.publish(summary);
        return summary;
    }

    @Transactional
    public JobDtos.Summary submitOllamaPull(String modelName) {
        UUID id = UUID.randomUUID();
        Job job = jobs.save(Job.queued(id, JobType.OLLAMA_PULL, null, "ollama", "pull", Map.of("name", modelName)));
        try {
            JsonNode accepted = engine.ollamaPull(modelName, id.toString());
            if (accepted == null || !id.toString().equals(accepted.path("job_id").asText())) {
                throw new IllegalStateException("AI engine returned an unexpected job identity.");
            }
        } catch (RuntimeException ex) {
            job.sync(JobStatus.FAILED, BigDecimal.ZERO, "Could not start Ollama pull", null, Instant.now(),
                    "OLLAMA_PULL_START_FAILED", "Ollama could not accept the model pull.", null);
            jobs.save(job);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Ollama could not accept the model pull.", ex);
        }
        JobDtos.Summary summary = JobDtos.Summary.from(job);
        events.publish(summary);
        return summary;
    }

    public record HubPreview(JsonNode plan) { }
    public record HubDownload(JobDtos.Summary job, long totalBytes, String commitSha) { }

    public HubPreview previewHubDownload(String repoId, String revision, List<String> files) {
        Map<String, Object> request = new LinkedHashMap<>();
        request.put("repo_id", repoId); request.put("revision", revision == null || revision.isBlank() ? "main" : revision);
        if (files != null && !files.isEmpty()) request.put("files", files);
        return new HubPreview(engine.hfPreview(request));
    }

    @Transactional
    public HubDownload submitHubDownload(String repoId, String revision, List<String> files, long confirmedBytes, String destinationName) {
        String rev = revision == null || revision.isBlank() ? "main" : revision;
        Map<String, Object> previewRequest = new LinkedHashMap<>();
        previewRequest.put("repo_id", repoId); previewRequest.put("revision", rev);
        if (files != null && !files.isEmpty()) previewRequest.put("files", files);
        JsonNode plan = engine.hfPreview(previewRequest);
        long actualBytes = plan.path("total_bytes").asLong(-1);
        if (actualBytes < 0 || confirmedBytes != actualBytes) throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Confirm the exact Hugging Face download size shown in the preview.");
        if (!plan.path("fits_on_disk").asBoolean(false)) throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "The download does not fit on the configured data drive.");
        UUID id = UUID.randomUUID();
        String pinnedRevision = plan.path("commit_sha").asText();
        if (pinnedRevision.isBlank()) throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Hugging Face preview did not resolve a commit.");
        Map<String, Object> config = new LinkedHashMap<>();
        config.put("repoId", repoId); config.put("revision", pinnedRevision); config.put("commitSha", pinnedRevision);
        config.put("totalBytes", actualBytes); config.put("destinationName", destinationName);
        config.put("files", files == null ? List.of() : List.copyOf(files));
        Job job = jobs.save(Job.queued(id, JobType.HF_DOWNLOAD, null, "huggingface", "download", config));
        Map<String, Object> request = new LinkedHashMap<>(previewRequest);
        request.put("revision", pinnedRevision);
        request.put("job_id", id.toString()); request.put("confirmed_total_bytes", actualBytes);
        if (destinationName != null && !destinationName.isBlank()) request.put("dest_name", destinationName);
        try {
            JsonNode accepted = engine.hfDownload(request);
            if (accepted == null || !id.toString().equals(accepted.path("job_id").asText())) throw new IllegalStateException("AI engine returned an unexpected job identity.");
        } catch (RuntimeException ex) {
            job.sync(JobStatus.FAILED, BigDecimal.ZERO, "Could not start Hugging Face download", null, Instant.now(),
                    "HF_DOWNLOAD_START_FAILED", "The AI engine could not start the download.", null);
            jobs.save(job);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "The AI engine could not start the download.", ex);
        }
        JobDtos.Summary summary = JobDtos.Summary.from(job); events.publish(summary);
        return new HubDownload(summary, actualBytes, plan.path("commit_sha").asText());
    }

    @Transactional
    public JobDtos.Summary submitPerplexity(UUID artifactId, Map<String, Object> config) {
        ModelArtifact artifact = models.getEntity(artifactId);
        Path relative = relativeModelPath(artifact);
        UUID id = UUID.randomUUID();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("job_id", id.toString()); payload.put("path", relative.toString()); payload.put("config", config);
        return startAnalysisJob(id, JobType.EVALUATE, artifact, "llamacpp", "perplexity", config, payload, engine::evaluatePerplexity);
    }

    @Transactional(readOnly = true)
    public JsonNode validateGenerationEvaluation(List<UUID> artifactIds, String datasetPath, Map<String, Object> config) {
        return engine.validateGenerationEvaluation(generationEvaluationPayload(artifactIds, datasetPath, config,
                "00000000-0000-0000-0000-000000000001"));
    }

    @Transactional
    public JobDtos.Summary submitGenerationEvaluation(List<UUID> artifactIds, String datasetPath, Map<String, Object> config) {
        Map<String, Object> payload = generationEvaluationPayload(artifactIds, datasetPath, config, UUID.randomUUID().toString());
        UUID id = UUID.fromString((String) payload.get("job_id"));
        ModelArtifact baseline = models.getEntity(artifactIds.getFirst());
        Map<String, Object> stored = new LinkedHashMap<>();
        stored.put("artifactIds", artifactIds.stream().map(UUID::toString).toList());
        stored.put("datasetPath", datasetPath); stored.put("config", config);
        Job job = jobs.save(Job.queued(id, JobType.EVALUATE, baseline, "llamacpp", "generation_evaluation", stored));
        try {
            JsonNode accepted = engine.startGenerationEvaluation(payload);
            if (accepted == null || !id.toString().equals(accepted.path("job_id").asText())) throw new IllegalStateException("AI engine returned an unexpected job identity.");
        } catch (RuntimeException ex) {
            job.sync(JobStatus.FAILED, BigDecimal.ZERO, "Could not start evaluation", null, Instant.now(),
                    "EVALUATION_START_FAILED", "The AI engine could not accept the evaluation job.", null);
            evaluationRuns.recordTerminalJob(job);
            jobs.save(job);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "The AI engine could not accept the evaluation job.", ex);
        }
        JobDtos.Summary summary = JobDtos.Summary.from(job); events.publish(summary); return summary;
    }

    private Map<String, Object> generationEvaluationPayload(List<UUID> artifactIds, String datasetPath,
                                                             Map<String, Object> config, String jobId) {
        if (artifactIds == null || artifactIds.size() < 2 || artifactIds.size() > 4 || artifactIds.stream().distinct().count() != artifactIds.size()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Select between two and four distinct model artifacts.");
        }
        List<Map<String, Object>> modelsPayload = new java.util.ArrayList<>();
        for (UUID artifactId : artifactIds) {
            ModelArtifact artifact = models.getEntity(artifactId);
            Path path = relativeModelPath(artifact);
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("artifact_id", artifact.getId().toString()); item.put("display_name", artifact.getDisplayName());
            if (artifact.getChecksum() == null || !artifact.getChecksum().matches("(?i)[0-9a-f]{64}")) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Every comparison model must have a verified SHA-256 checksum; re-import the model first.");
            }
            item.put("checksum_sha256", artifact.getChecksum()); item.put("path", path.toString()); modelsPayload.add(item);
        }
        Map<String, Object> cleanConfig = new LinkedHashMap<>(config == null ? Map.of() : config);
        cleanConfig.put("dataset_path", datasetPath);
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("job_id", jobId); payload.put("models", modelsPayload); payload.put("config", cleanConfig);
        return payload;
    }

    @Transactional
    public JobDtos.Summary submitBenchmark(UUID artifactId, boolean ollama, Map<String, Object> config) {
        ModelArtifact artifact = artifactId == null ? null : models.getEntity(artifactId);
        UUID id = UUID.randomUUID();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("job_id", id.toString()); payload.put("config", config);
        if (!ollama) {
            if (artifact == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Select a registered GGUF model for a llama.cpp benchmark.");
            payload.put("path", relativeModelPath(artifact).toString());
        }
        return startAnalysisJob(id, JobType.BENCHMARK, artifact, ollama ? "ollama" : "llamacpp", "benchmark", config,
                payload, ollama ? engine::benchmarkOllama : engine::benchmarkLlamaCpp);
    }

    private JobDtos.Summary startAnalysisJob(UUID id, JobType type, ModelArtifact artifact, String engineId, String operation,
                                             Map<String, Object> config, Map<String, Object> payload,
                                             java.util.function.Function<Map<String, Object>, JsonNode> submit) {
        Job job = jobs.save(Job.queued(id, type, artifact, engineId, operation, config));
        try {
            JsonNode accepted = submit.apply(payload);
            if (accepted == null || !id.toString().equals(accepted.path("job_id").asText())) throw new IllegalStateException("AI engine returned an unexpected job identity.");
        } catch (RuntimeException ex) {
            job.sync(JobStatus.FAILED, BigDecimal.ZERO, "Could not start analysis job", null, Instant.now(),
                    "ANALYSIS_START_FAILED", "The AI engine could not accept the analysis job.", null);
            recordAnalysisRun(job);
            jobs.save(job);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "The AI engine could not accept the analysis job.", ex);
        }
        JobDtos.Summary summary = JobDtos.Summary.from(job); events.publish(summary); return summary;
    }

    private Path relativeModelPath(ModelArtifact artifact) {
        Path root = rootReal();
        try {
            Path model = Path.of(artifact.getStoragePath()).toRealPath();
            if (!model.startsWith(root) || model.equals(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Model path is outside the configured data directory.");
            return root.relativize(model);
        } catch (IOException ex) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Model path is not available.", ex); }
    }

    @Transactional(readOnly = true)
    public List<JobDtos.Summary> list() { return jobs.findTop100ByOrderByCreatedAtDesc().stream().map(JobDtos.Summary::from).toList(); }

    @Transactional(readOnly = true)
    public JobDtos.Page page(int requestedPage, int requestedSize) {
        int page = Math.max(0, requestedPage);
        int size = Math.max(1, Math.min(100, requestedSize));
        var results = jobs.findAll(PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt")));
        return new JobDtos.Page(results.getContent().stream().map(JobDtos.Summary::from).toList(),
                results.getTotalElements(), results.getTotalPages(), page, size);
    }

    @Transactional
    public void deleteHistory(List<UUID> requestedIds) {
        if (requestedIds == null || requestedIds.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Select at least one job to delete.");
        }
        List<UUID> ids = requestedIds.stream().distinct().toList();
        List<Job> selected = jobs.findAllById(ids);
        if (selected.size() != ids.size()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "One or more selected jobs were not found.");
        }
        if (selected.stream().anyMatch(job -> !job.getStatus().terminal())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Active jobs cannot be deleted. Cancel them and wait for a terminal status first.");
        }
        jobs.deleteExperimentLinks(ids);
        jobs.deleteAllByIdInBatch(ids);
    }

    @Transactional(readOnly = true)
    public JobDtos.Summary get(UUID id) { return JobDtos.Summary.from(require(id)); }

    @Transactional
    public JobDtos.Summary retry(UUID id) {
        Job original = require(id);
        if (original.getStatus() != JobStatus.FAILED && original.getStatus() != JobStatus.CANCELLED) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Only failed or cancelled jobs can be retried.");
        }

        Map<String, Object> config = original.getConfig() == null ? Map.of() : original.getConfig();
        JobDtos.Summary created = switch (original.getType()) {
            case OPTIMIZE -> retryOptimization(original, config);
            case EVALUATE -> retryEvaluation(original, config);
            case BENCHMARK -> submitBenchmark(
                    original.getInputArtifact() == null ? null : original.getInputArtifact().getId(),
                    "ollama".equals(original.getEngineId()), config);
            case OLLAMA_PULL -> {
                Object model = config.get("name");
                if (!(model instanceof String name) || name.isBlank()) throw retryUnavailable();
                yield submitOllamaPull(name);
            }
            case HF_DOWNLOAD -> retryHubDownload(config);
            default -> throw retryUnavailable();
        };

        Job retry = require(created.id());
        retry.setRetryOf(original);
        Job saved = jobs.save(retry);
        JobDtos.Summary summary = JobDtos.Summary.from(saved);
        events.publish(summary);
        return summary;
    }

    private JobDtos.Summary retryOptimization(Job original, Map<String, Object> stored) {
        Map<String, Object> output = objectMap(stored.get("output"));
        String filename = output.get("filename") instanceof String value ? value : null;
        return submitOptimization(new JobDtos.StartOptimizationRequest(
                original.getInputArtifact() == null ? null : original.getInputArtifact().getId(),
                original.getEngineId(), original.getOperationId(), objectMap(stored.get("config")),
                retryFilename(filename), Boolean.TRUE.equals(stored.get("keepIntermediates"))));
    }

    private JobDtos.Summary retryEvaluation(Job original, Map<String, Object> config) {
        if ("generation_evaluation".equals(original.getOperationId())) {
            Object rawDataset = config.get("datasetPath");
            Object rawIds = config.get("artifactIds");
            if (!(rawDataset instanceof String dataset) || !(rawIds instanceof List<?> values)) throw retryUnavailable();
            List<UUID> ids = values.stream().map(String::valueOf).map(value -> {
                try { return UUID.fromString(value); }
                catch (IllegalArgumentException ex) { throw retryUnavailable(); }
            }).toList();
            return submitGenerationEvaluation(ids, dataset, objectMap(config.get("config")));
        }
        if ("perplexity".equals(original.getOperationId()) && original.getInputArtifact() != null) {
            return submitPerplexity(original.getInputArtifact().getId(), config);
        }
        throw retryUnavailable();
    }

    private JobDtos.Summary retryHubDownload(Map<String, Object> config) {
        String repo = stringValue(config.get("repoId"));
        String revision = stringValue(config.get("commitSha"));
        if (revision == null) revision = stringValue(config.get("revision"));
        long confirmedBytes = config.get("totalBytes") instanceof Number value ? value.longValue() : -1;
        List<String> files = config.get("files") instanceof List<?> list ? list.stream().map(String::valueOf).toList() : List.of();
        if (repo == null || confirmedBytes < 0) throw retryUnavailable();
        JsonNode preview = engine.hfPreview(Map.of("repo_id", repo, "revision", revision == null ? "main" : revision,
                "files", files));
        if (preview.path("total_bytes").asLong(-1) != confirmedBytes) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "The Hugging Face download size changed. Review the new preview before retrying.");
        }
        return submitHubDownload(repo, revision, files, confirmedBytes,
                retryDestination(stringValue(config.get("destinationName")))).job();
    }

    private static Map<String, Object> objectMap(Object value) {
        if (!(value instanceof Map<?, ?> map)) return Map.of();
        Map<String, Object> result = new LinkedHashMap<>();
        map.forEach((key, item) -> result.put(String.valueOf(key), item));
        return result;
    }

    private static String stringValue(Object value) { return value instanceof String text && !text.isBlank() ? text : null; }

    private static String retryFilename(String filename) {
        if (filename == null || filename.isBlank()) return "retry-" + UUID.randomUUID().toString().substring(0, 8) + ".gguf";
        String suffix = "-retry-" + UUID.randomUUID().toString().substring(0, 8);
        int dot = filename.lastIndexOf('.');
        return dot > 0 ? filename.substring(0, dot) + suffix + filename.substring(dot) : filename + suffix;
    }

    private static String retryDestination(String name) {
        String suffix = "-retry-" + UUID.randomUUID().toString().substring(0, 8);
        if (name == null || name.isBlank()) return "model" + suffix;
        int dot = name.lastIndexOf('.');
        String stem = dot > 0 ? name.substring(0, dot) : name;
        return stem + suffix;
    }

    private static ResponseStatusException retryUnavailable() {
        return new ResponseStatusException(HttpStatus.CONFLICT, "This job type does not have enough saved information for a safe retry.");
    }

    @Transactional
    public JobDtos.Summary cancel(UUID id) {
        Job job = require(id);
        if (!job.getStatus().terminal()) {
            JsonNode remote = engine.cancelJob(id.toString());
            sync(job, remote);
            job = jobs.save(job);
            events.publish(JobDtos.Summary.from(job));
        }
        return JobDtos.Summary.from(job);
    }

    @Transactional
    public JsonNode logs(UUID id, int after, int limit) {
        Job job = require(id);
        ingestLogs(job);
        long cursor = Math.max(0, after);
        List<JobLog> entries = jobLogs.findByJob_IdAndIdGreaterThanOrderByIdAsc(id, cursor,
                PageRequest.of(0, Math.min(1000, Math.max(1, limit))));
        ObjectNode response = mapper.createObjectNode();
        ArrayNode data = response.putArray("entries");
        for (JobLog entry : entries) {
            ObjectNode item = data.addObject();
            item.put("ts", entry.getTimestamp().toString());
            item.put("level", entry.getLevel());
            item.put("message", entry.getMessage());
        }
        response.put("next", entries.isEmpty() ? cursor : entries.getLast().getId());
        return response;
    }

    @Transactional(readOnly = true)
    public Path evaluationSamples(UUID id) {
        Job job = require(id);
        Map<String, Object> result = job.getResult();
        if (job.getType() != JobType.EVALUATE || result == null
                || !"generation_evaluation".equals(result.get("kind"))
                || !(result.get("samples_file") instanceof String value) || value.isBlank()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "This job has no saved generation samples.");
        }
        try {
            Path root = rootReal();
            Path samples = Path.of(value).toRealPath();
            Path expected = root.resolve("jobs").resolve(id.toString()).resolve("evaluation-samples.jsonl").normalize();
            if (!samples.equals(expected) || !samples.startsWith(root) || !Files.isRegularFile(samples)) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Saved evaluation samples are unavailable.");
            }
            return samples;
        } catch (IOException ex) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Saved evaluation samples are unavailable.", ex);
        }
    }

    @Scheduled(fixedDelayString = "${llmforge.jobs.poll-ms:2000}")
    @Transactional
    public void refreshActiveJobs() {
        if (!pollingEnabled) return;
        for (Job job : jobs.findAllByStatusIn(List.of(JobStatus.QUEUED, JobStatus.VALIDATING, JobStatus.RUNNING, JobStatus.CANCELLING))) {
            try {
                sync(job, engine.getJob(job.getId().toString()));
                ingestLogs(job);
                if (job.getStatus() == JobStatus.SUCCEEDED && job.getOutputArtifact() == null && job.getType() == JobType.OPTIMIZE) {
                    try { registerOptimizedOutput(job); }
                    catch (RuntimeException ex) {
                        discardUnregisteredOutput(job);
                        job.failArtifactRegistration(Instant.now());
                    }
                }
                if (job.getStatus() == JobStatus.SUCCEEDED && job.getOutputArtifact() == null && job.getType() == JobType.HF_DOWNLOAD) {
                    try { registerHubDownload(job); }
                    catch (RuntimeException ex) {
                        discardUnregisteredOutput(job);
                        job.failArtifactRegistration(Instant.now());
                    }
                }
                if (job.getStatus().terminal()) recordAnalysisRun(job);
                Job saved = jobs.save(job);
                events.publish(JobDtos.Summary.from(saved));
            }
            catch (RestClientResponseException ex) {
                if (ex.getStatusCode().value() == 404) {
                    job.sync(JobStatus.FAILED, job.getProgress(), "Engine job record was not found", job.getStartedAt(),
                            Instant.now(), "ENGINE_JOB_NOT_FOUND", "The AI engine no longer has this job record.", null);
                    recordAnalysisRun(job);
                    Job saved = jobs.save(job);
                    events.publish(JobDtos.Summary.from(saved));
                }
            }
            catch (RuntimeException ex) {
                // The engine can be briefly unavailable during startup. Keep the last durable state and retry.
            }
        }
    }

    private void ingestLogs(Job job) {
        if (!logSyncInProgress.add(job.getId())) return;
        try {
            int cursor = job.getEngineLogCursor();
            JsonNode remote;
            try { remote = engine.getJobLogs(job.getId().toString(), cursor, 1000); }
            catch (RestClientException ex) { return; }
            if (remote == null) return;
            JsonNode entries = remote.path("entries");
            List<JobLog> additions = new java.util.ArrayList<>();
            if (entries.isArray()) for (JsonNode entry : entries) {
                String timestamp = text(entry, "ts", text(entry, "timestamp", null));
                Instant parsed = null;
                if (timestamp != null) try { parsed = Instant.parse(timestamp); } catch (RuntimeException ignored) { }
                additions.add(JobLog.fromEngine(job, parsed, text(entry, "level", "INFO"), text(entry, "message", "")));
            }
            if (!additions.isEmpty()) jobLogs.saveAll(additions);
            int next = remote.path("next").asInt(cursor + additions.size());
            if (next > cursor) {
                job.setEngineLogCursor(next);
                jobs.save(job);
            }
        } finally {
            logSyncInProgress.remove(job.getId());
        }
    }

    private void recordAnalysisRun(Job job) {
        if (job.getType() == JobType.EVALUATE) evaluationRuns.recordTerminalJob(job);
        else if (job.getType() == JobType.BENCHMARK) benchmarkRuns.recordTerminalJob(job);
    }

    private void sync(Job job, JsonNode remote) {
        JobStatus status;
        try { status = JobStatus.valueOf(remote.path("status").asText("RUNNING")); }
        catch (IllegalArgumentException ex) { status = JobStatus.FAILED; }
        JsonNode rawProgress = remote.get("progress");
        BigDecimal progress = rawProgress == null || rawProgress.isNull() ? null : BigDecimal.valueOf(rawProgress.asDouble()).setScale(2, java.math.RoundingMode.HALF_UP);
        Map<String, Object> result = remote.hasNonNull("result") && remote.get("result").isObject()
                ? mapper.convertValue(remote.get("result"), new TypeReference<>() { }) : job.getResult();
        job.sync(status, progress, text(remote, "stage", job.getStage()), instant(remote, "started_at"),
                instant(remote, "finished_at"), text(remote, "error_code", null), text(remote, "error_message", null), result);
    }

    private void registerOptimizedOutput(Job job) {
        Map<String, Object> result = job.getResult();
        if (result == null) throw new IllegalStateException("Successful optimization has no result metadata.");
        Object rawPath = result.get("output_path");
        Object rawChecksum = result.get("checksum_sha256");
        if (!(rawPath instanceof String outputPath) || !(rawChecksum instanceof String checksum)) {
            throw new IllegalStateException("Successful optimization result is missing output identity.");
        }
        Path root = rootReal();
        try {
            Path output = Path.of(outputPath).toRealPath();
            if (!output.startsWith(root) || !Files.isRegularFile(output)) throw new IllegalStateException("Optimized output is not a regular file inside the data root.");
            String actualChecksum = sha256(output);
            if (!actualChecksum.equalsIgnoreCase(checksum)) throw new IllegalStateException("Optimized output checksum does not match the AI engine result.");

            JsonNode info = mapper.valueToTree(result.get("output_info"));
            ModelFormat format;
            try { format = ModelFormat.valueOf(info.path("format").asText("GGUF")); }
            catch (IllegalArgumentException ex) { throw new IllegalStateException("Output format is unsupported for registry.", ex); }
            if (!info.path("complete").asBoolean(false)) throw new IllegalStateException("AI engine reported an incomplete optimized output.");
            Map<String, Object> metadata = new LinkedHashMap<>();
            metadata.put("engineId", result.get("engine_id"));
            metadata.put("engineVersion", result.get("engine_version"));
            metadata.put("operationId", result.get("operation_id"));
            metadata.put("elapsedSeconds", result.get("elapsed_s"));
            metadata.put("peakRssBytes", result.get("peak_rss_bytes"));
            metadata.put("stats", result.getOrDefault("stats", Map.of()));
            if (info.path("metadata").isObject()) info.path("metadata").fields().forEachRemaining(field -> metadata.put(field.getKey(), field.getValue()));
            String displayName = output.getFileName().toString();
            ModelArtifact artifact = ModelArtifact.derived(displayName, output.toString(), format,
                    text(info, "architecture", null), info.hasNonNull("parameter_count") ? info.path("parameter_count").asLong() : null,
                    Files.size(output), text(info, "quantization", null), actualChecksum, metadata, "OPTIMIZED", job.getInputArtifact());
            Path outputRoot = Files.isDirectory(output) ? output : output.getParent();
            JsonNode files = info.path("files");
            if (files.isArray()) for (JsonNode file : files) {
                String relative = text(file, "relative_path", "");
                if (relative.isBlank()) continue;
                Path source = outputRoot.resolve(relative).normalize().toRealPath();
                if (!source.startsWith(outputRoot.toRealPath()) || !Files.isRegularFile(source)) throw new IllegalStateException("Output file entry escaped its registered folder.");
                artifact.addFile(ModelFile.of(artifact, relative, Files.size(source), sha256(source),
                        file.hasNonNull("shard_index") ? file.path("shard_index").asInt() : null,
                        file.hasNonNull("shard_count") ? file.path("shard_count").asInt() : null));
            }
            job.setOutputArtifact(artifacts.save(artifact));
        } catch (IOException ex) {
            throw new IllegalStateException("Could not verify optimized output files.", ex);
        }
    }

    private void registerHubDownload(Job job) {
        Map<String, Object> result = job.getResult();
        if (result == null) throw new IllegalStateException("Successful Hub download has no result metadata.");
        JsonNode info = mapper.valueToTree(result.get("info"));
        Path root = rootReal();
        String primaryValue = text(info, "primary_path", null);
        if (primaryValue == null) throw new IllegalStateException("Hub download did not return a model path.");
        try {
            Path primary = Path.of(primaryValue).toRealPath();
            if (!primary.startsWith(root)) throw new IllegalStateException("Hub model is outside the data root.");
            ModelFormat format;
            try { format = ModelFormat.valueOf(info.path("format").asText("UNKNOWN")); }
            catch (IllegalArgumentException ex) { format = ModelFormat.UNKNOWN; }
            if (!info.path("complete").asBoolean(false)) throw new IllegalStateException("Downloaded model inspection reported missing files.");

            Path downloadRoot = Path.of(String.valueOf(result.getOrDefault("path", ""))).toRealPath();
            if (!downloadRoot.startsWith(root) || !Files.isDirectory(downloadRoot)) throw new IllegalStateException("Hub download folder is outside the data root.");
            Map<String, String> verified = new LinkedHashMap<>();
            JsonNode downloaded = mapper.valueToTree(result.get("files"));
            if (downloaded.isArray()) for (JsonNode item : downloaded) {
                String name = text(item, "name", null); String hash = text(item, "sha256_verified", null);
                if (name == null || hash == null || name.isBlank()) throw new IllegalStateException("Hub download omitted a file checksum.");
                Path relative = Path.of(name).normalize();
                if (relative.isAbsolute() || relative.startsWith("..")) throw new IllegalStateException("Hub download returned an unsafe file path.");
                Path actual = downloadRoot.resolve(relative).normalize().toRealPath();
                if (!actual.startsWith(downloadRoot) || !Files.isRegularFile(actual) || !sha256(actual).equalsIgnoreCase(hash)) {
                    throw new IllegalStateException("A downloaded file checksum changed after engine verification.");
                }
                verified.put(name, hash);
            }
            if (verified.isEmpty()) throw new IllegalStateException("Hub download did not return any verified files.");
            Path fileRoot = Files.isDirectory(primary) ? primary : primary.getParent();
            JsonNode modelFiles = info.path("files");
            List<String> hashes = new java.util.ArrayList<>();
            long totalSize = 0;
            ModelArtifact artifact = ModelArtifact.fromHub(
                    text(info, "name", primary.getFileName().toString()),
                    String.valueOf(result.getOrDefault("repo_id", "")), primary.toString(), format, text(info, "architecture", null),
                    info.hasNonNull("parameter_count") ? info.path("parameter_count").asLong() : null,
                    info.path("total_size_bytes").asLong(0), text(info, "quantization", null), "pending", Map.of());
            if (modelFiles.isArray()) for (JsonNode file : modelFiles) {
                String relative = text(file, "relative_path", ""); if (relative.isBlank()) continue;
                Path actual = fileRoot.resolve(relative).normalize().toRealPath();
                if (!actual.startsWith(root) || !Files.isRegularFile(actual)) throw new IllegalStateException("A downloaded file resolves outside the data root.");
                String sum = sha256(actual); String expected = verified.get(relative);
                if (expected == null || !sum.equalsIgnoreCase(expected)) throw new IllegalStateException("A registered model file is absent from the verified download list or has changed.");
                hashes.add(relative + "\u0000" + sum); totalSize += Files.size(actual);
                artifact.addFile(ModelFile.of(artifact, relative, Files.size(actual), sum,
                        file.hasNonNull("shard_index") ? file.path("shard_index").asInt() : null,
                        file.hasNonNull("shard_count") ? file.path("shard_count").asInt() : null));
            }
            Map<String, Object> metadata = new LinkedHashMap<>();
            if (info.path("metadata").isObject()) info.path("metadata").fields().forEachRemaining(field -> metadata.put(field.getKey(), field.getValue()));
            for (String key : List.of("license", "multimodal", "adapter_only", "tokenizer_present", "config_present", "shard_count")) {
                JsonNode value = info.get(key); if (value != null && !value.isNull()) metadata.put(key, value.isValueNode() ? value.asText() : value);
            }
            metadata.put("license", result.get("license")); metadata.put("commitSha", result.get("commit_sha")); metadata.put("sourceUrl", result.get("source_url"));
            String checksum = aggregateHashes(hashes);
            ModelArtifact registered = ModelArtifact.fromHub(artifact.getDisplayName(), artifact.getSourceIdentifier(),
                    artifact.getStoragePath(), artifact.getFormat(), artifact.getArchitecture(), artifact.getParameterCount(),
                    totalSize, artifact.getQuantization(), checksum, metadata);
            for (ModelFile file : artifact.getFiles()) registered.addFile(ModelFile.of(registered, file.getRelativePath(), file.getFileSize(),
                    file.getChecksum(), file.getShardIndex(), file.getShardCount()));
            job.setOutputArtifact(artifacts.save(registered));
        } catch (IOException ex) { throw new IllegalStateException("Could not verify downloaded Hugging Face files.", ex); }
    }

    private static String aggregateHashes(List<String> hashes) {
        if (hashes.size() == 1) return hashes.getFirst().substring(hashes.getFirst().indexOf('\u0000') + 1);
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            hashes.stream().sorted().forEach(entry -> { digest.update(entry.getBytes(java.nio.charset.StandardCharsets.UTF_8)); digest.update((byte) 0); });
            return java.util.HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) { throw new IllegalStateException("SHA-256 is unavailable.", impossible); }
    }

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (var input = Files.newInputStream(path)) {
                byte[] buffer = new byte[1024 * 1024]; int read;
                while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
            }
            return java.util.HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) { throw new IllegalStateException("SHA-256 is unavailable.", impossible); }
    }

    private void discardUnregisteredOutput(Job job) {
        try {
            Object rawPath = job.getResult() == null ? null : job.getResult().getOrDefault("output_path", job.getResult().get("path"));
            if (!(rawPath instanceof String value) || dataRoot == null) return;
            Path root = dataRoot.toAbsolutePath().normalize().toRealPath();
            Path output = Path.of(value).toRealPath();
            if (output.startsWith(root) && (Files.isRegularFile(output) || Files.isDirectory(output)) && !artifacts.existsByStoragePath(output.toString())) {
                if (Files.isDirectory(output)) try (var walk = Files.walk(output)) { walk.sorted(java.util.Comparator.reverseOrder()).forEach(path -> { try { Files.deleteIfExists(path); } catch (IOException ignored) { } }); }
                else Files.deleteIfExists(output);
            }
        } catch (IOException | RuntimeException ignored) {
            // The failed job remains visible and no artifact is registered; cleanup can be handled manually if the file is locked.
        }
    }

    private Job require(UUID id) {
        return jobs.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Job was not found."));
    }

    private Path rootReal() {
        if (dataRoot == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Set LLMFORGE_DATA_DIR first.");
        try { return dataRoot.toAbsolutePath().normalize().toRealPath(); }
        catch (IOException ex) { throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "The configured data directory is not available.", ex); }
    }

    private static String text(JsonNode node, String key, String fallback) {
        JsonNode value = node.get(key); return value == null || value.isNull() ? fallback : value.asText();
    }
    private static Instant instant(JsonNode node, String key) {
        String value = text(node, key, null); return value == null || value.isBlank() ? null : Instant.parse(value);
    }
}
