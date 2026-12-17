package com.llmforge.ai.client;

import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

@Component
public class AiEngineClient {
    private final RestClient client;

    public AiEngineClient(RestClient.Builder builder,
                          @Value("${llmforge.ai-engine.url:http://127.0.0.1:8001}") String baseUrl,
                          @Value("${llmforge.ai-engine.token:}") String token) {
        RestClient.Builder configured = builder.baseUrl(baseUrl);
        if (token != null && !token.isBlank()) configured.defaultHeader("x-llmforge-token", token);
        this.client = configured.build();
    }

    public JsonNode inspect(String relativePath) {
        return client.post().uri("/api/inspect").body(Map.of("path", relativePath))
                .retrieve().body(JsonNode.class);
    }

    public JsonNode capabilities() {
        return client.get().uri("/api/capabilities").retrieve().body(JsonNode.class);
    }

    public JsonNode tools() {
        return client.get().uri("/api/tools").retrieve().body(JsonNode.class);
    }

    public JsonNode installGptqModel() {
        return client.post().uri("/api/tools/gptqmodel/install").retrieve().body(JsonNode.class);
    }

    public JsonNode compatibility(String relativePath) {
        return client.post().uri("/api/compatibility").body(Map.of("path", relativePath))
                .retrieve().body(JsonNode.class);
    }

    public JsonNode validateOperation(Map<String, Object> request) {
        return client.post().uri("/api/operations/validate").body(request).retrieve().body(JsonNode.class);
    }

    public JsonNode executeOperation(Map<String, Object> request) {
        return client.post().uri("/api/operations/execute").body(request).retrieve().body(JsonNode.class);
    }

    public JsonNode getJob(String jobId) {
        return client.get().uri("/api/jobs/{id}", jobId).retrieve().body(JsonNode.class);
    }

    public JsonNode cancelJob(String jobId) {
        return client.post().uri("/api/jobs/{id}/cancel", jobId).retrieve().body(JsonNode.class);
    }

    public JsonNode getJobLogs(String jobId, int after, int limit) {
        return client.get().uri(uri -> uri.path("/api/jobs/{id}/logs").queryParam("after", after)
                .queryParam("limit", limit).build(jobId)).retrieve().body(JsonNode.class);
    }

    public JsonNode ollamaStatus() { return client.get().uri("/api/ollama/status").retrieve().body(JsonNode.class); }
    public JsonNode ollamaModels() { return client.get().uri("/api/ollama/models").retrieve().body(JsonNode.class); }
    public JsonNode ollamaShow(String name) { return client.post().uri("/api/ollama/show").body(Map.of("name", name)).retrieve().body(JsonNode.class); }
    public JsonNode ollamaPreview(String name) {
        try {
            return client.post().uri("/api/ollama/preview").body(Map.of("name", name)).retrieve().body(JsonNode.class);
        } catch (HttpClientErrorException ex) {
            String reason = ex.getStatusText();
            try {
                JsonNode error = new ObjectMapper().readTree(ex.getResponseBodyAsString());
                reason = error.path("message").asText(reason);
            } catch (Exception ignored) { }
            throw new ResponseStatusException(ex.getStatusCode(), reason, ex);
        }
    }
    public JsonNode ollamaPull(String name, String jobId) {
        return client.post().uri("/api/ollama/pull").body(Map.of("name", name, "job_id", jobId)).retrieve().body(JsonNode.class);
    }

    public JsonNode hfPreview(Map<String, Object> request) {
        return client.post().uri("/api/hf/preview").body(request).retrieve().body(JsonNode.class);
    }
    public JsonNode hfDownload(Map<String, Object> request) {
        return client.post().uri("/api/hf/download").body(request).retrieve().body(JsonNode.class);
    }

    public JsonNode evaluatePerplexity(Map<String, Object> request) {
        return client.post().uri("/api/evaluation/perplexity").body(request).retrieve().body(JsonNode.class);
    }
    public JsonNode benchmarkLlamaCpp(Map<String, Object> request) {
        return client.post().uri("/api/benchmark/llamacpp").body(request).retrieve().body(JsonNode.class);
    }
    public JsonNode benchmarkOllama(Map<String, Object> request) {
        return client.post().uri("/api/benchmark/ollama").body(request).retrieve().body(JsonNode.class);
    }
    public JsonNode validateGenerationEvaluation(Map<String, Object> request) {
        return client.post().uri("/api/evaluation/generation/validate").body(request).retrieve().body(JsonNode.class);
    }
    public JsonNode startGenerationEvaluation(Map<String, Object> request) {
        return client.post().uri("/api/evaluation/generation").body(request).retrieve().body(JsonNode.class);
    }

    public boolean health() {
        return client.get().uri("/health").retrieve().toBodilessEntity().getStatusCode().is2xxSuccessful();
    }
}
