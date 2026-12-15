package com.llmforge.common.api;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import com.llmforge.ai.client.AiEngineClient;

/** Health endpoint consumed by the local UI and Windows launcher. */
@RestController
@RequestMapping(ApiPaths.SYSTEM)
public class SystemController {
    private final JdbcTemplate jdbc;
    private final AiEngineClient aiEngine;

    public SystemController(JdbcTemplate jdbc, AiEngineClient aiEngine) {
        this.jdbc = jdbc;
        this.aiEngine = aiEngine;
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, Object>> health() {
        Map<String, Map<String, String>> components = new LinkedHashMap<>();
        components.put("backend", component("UP", "Spring Boot is responding"));
        try {
            jdbc.queryForObject("SELECT 1", Integer.class);
            components.put("database", component("UP", "Database connection is available"));
        } catch (RuntimeException ex) {
            components.put("database", component("DOWN", "Database connection is unavailable"));
        }
        try {
            aiEngine.health();
            components.put("aiEngine", component("UP", "AI engine is responding"));
        } catch (RuntimeException ex) {
            components.put("aiEngine", component("DOWN", "AI engine is unavailable"));
        }

        boolean healthy = components.values().stream().allMatch(value -> "UP".equals(value.get("status")));
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", healthy ? "UP" : "DEGRADED");
        body.put("timestamp", Instant.now().toString());
        body.put("components", components);
        return ResponseEntity.ok(body);
    }

    @GetMapping("/capabilities")
    public JsonNode capabilities() {
        return aiEngine.capabilities();
    }

    private static Map<String, String> component(String status, String message) {
        return Map.of("status", status, "message", message);
    }
}
