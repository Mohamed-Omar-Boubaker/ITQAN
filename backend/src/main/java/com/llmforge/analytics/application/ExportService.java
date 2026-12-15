package com.llmforge.analytics.application;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobStatus;
import com.llmforge.job.domain.JobType;
import com.llmforge.job.infrastructure.JobRepository;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ExportService {
    private final JobRepository jobs;
    private final ObjectMapper mapper;

    public ExportService(JobRepository jobs, ObjectMapper mapper) {
        this.jobs = jobs;
        this.mapper = mapper;
    }

    public record CompareRun(UUID jobId, String jobType, Instant completedAt, String configFingerprint,
                             Object config, Object model, Object metrics) { }
    private record CsvMetric(String value, boolean numeric) { }

    @Transactional(readOnly = true)
    public List<CompareRun> compare(List<UUID> jobIds) {
        List<Job> selected = loadComparable(jobIds);
        return selected.stream().map(job -> {
            Map<String, Object> result = job.getResult();
            return new CompareRun(job.getId(), job.getType().name(), job.getFinishedAt(),
                    text(result.get("config_fingerprint")), first(result, "config", "comparability"),
                    result.getOrDefault("model", result.get("models")), result.get("metrics"));
        }).toList();
    }

    @Transactional(readOnly = true)
    public ResponseEntity<byte[]> export(List<UUID> jobIds, String requestedFormat) {
        String format = requestedFormat == null ? "" : requestedFormat.trim().toUpperCase(java.util.Locale.ROOT);
        if (!format.equals("JSON") && !format.equals("CSV")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose JSON or CSV export format.");
        }
        List<CompareRun> rows = compare(jobIds);
        byte[] content;
        MediaType mediaType;
        String filename;
        if (format.equals("JSON")) {
            try { content = mapper.writerWithDefaultPrettyPrinter().writeValueAsBytes(rows); }
            catch (IOException ex) { throw new IllegalStateException("Could not serialize comparison JSON.", ex); }
            mediaType = MediaType.APPLICATION_JSON;
            filename = "llmforge-comparison.json";
        } else {
            content = csv(rows).getBytes(StandardCharsets.UTF_8);
            mediaType = MediaType.parseMediaType("text/csv; charset=UTF-8");
            filename = "llmforge-comparison.csv";
        }
        return ResponseEntity.ok().contentType(mediaType).contentLength(content.length)
                .header("Content-Disposition", "attachment; filename=\"" + filename + "\"")
                .body(content);
    }

    private List<Job> loadComparable(List<UUID> jobIds) {
        if (jobIds == null || jobIds.size() < 2 || jobIds.size() > 100
                || jobIds.stream().distinct().count() != jobIds.size()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Select between two and one hundred distinct analysis jobs.");
        }
        List<Job> selected = new ArrayList<>(jobIds.size());
        for (UUID id : jobIds) {
            Job job = jobs.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND,
                    "Analysis job " + id + " was not found."));
            if (job.getStatus() != JobStatus.SUCCEEDED || job.getResult() == null
                    || (job.getType() != JobType.EVALUATE && job.getType() != JobType.BENCHMARK)) {
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,
                        "Only successful evaluation and benchmark jobs can be compared or exported.");
            }
            selected.add(job);
        }
        return selected;
    }

    private String csv(List<CompareRun> rows) {
        StringBuilder out = new StringBuilder("job_id,job_type,completed_at,config_fingerprint,model,metric,value\r\n");
        for (CompareRun row : rows) {
            Map<String, String> base = new LinkedHashMap<>();
            base.put("job_id", row.jobId().toString());
            base.put("job_type", row.jobType());
            base.put("completed_at", row.completedAt() == null ? "" : row.completedAt().toString());
            base.put("config_fingerprint", row.configFingerprint() == null ? "" : row.configFingerprint());
            base.put("model", json(row.model()));
            JsonNode metrics = mapper.valueToTree(row.metrics());
            if (metrics == null || metrics.isNull() || !metrics.isContainerNode()) {
                appendCsvRow(out, base, "metrics", metrics == null || metrics.isNull() ? "Not reported" : metrics.asText());
                continue;
            }
            List<Map.Entry<String, CsvMetric>> leaves = new ArrayList<>();
            flatten(metrics, "metrics", leaves);
            if (leaves.isEmpty()) appendCsvRow(out, base, "metrics", "Not reported");
            else for (var leaf : leaves) appendCsvRow(out, base, leaf.getKey(), leaf.getValue().value(), leaf.getValue().numeric());
        }
        return out.toString();
    }

    private void flatten(JsonNode node, String path, List<Map.Entry<String, CsvMetric>> values) {
        if (node.isObject()) {
            node.fields().forEachRemaining(entry -> flatten(entry.getValue(), path + "." + entry.getKey(), values));
        } else if (node.isArray()) {
            values.add(Map.entry(path, new CsvMetric(node.toString(), false)));
        } else {
            values.add(Map.entry(path, new CsvMetric(node.isNull() ? "Not reported" : node.asText(), node.isNumber())));
        }
    }

    private void appendCsvRow(StringBuilder out, Map<String, String> base, String metric, String value) {
        appendCsvRow(out, base, metric, value, false);
    }

    private void appendCsvRow(StringBuilder out, Map<String, String> base, String metric, String value, boolean numeric) {
        out.append(csvCell(base.get("job_id"))).append(',').append(csvCell(base.get("job_type"))).append(',')
                .append(csvCell(base.get("completed_at"))).append(',').append(csvCell(base.get("config_fingerprint"))).append(',')
                .append(csvCell(base.get("model"))).append(',').append(csvCell(metric)).append(',').append(csvCell(value, !numeric)).append("\r\n");
    }

    private static String csvCell(String value) {
        return csvCell(value, true);
    }

    private static String csvCell(String value, boolean protectFormula) {
        String safe = value == null ? "" : value;
        if (protectFormula && !safe.isEmpty() && "=+-@\t\r".indexOf(safe.charAt(0)) >= 0) safe = "'" + safe;
        return "\"" + safe.replace("\"", "\"\"") + "\"";
    }

    private String json(Object value) {
        if (value == null) return "";
        try { return mapper.writeValueAsString(value); }
        catch (IOException ex) { return ""; }
    }

    private static Object first(Map<String, Object> values, String key, String fallback) {
        return values.containsKey(key) ? values.get(key) : values.get(fallback);
    }

    private static String text(Object value) { return value instanceof String string ? string : null; }
}
