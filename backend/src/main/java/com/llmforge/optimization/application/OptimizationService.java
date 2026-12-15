package com.llmforge.optimization.application;

import java.io.IOException;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.model.application.ModelService;
import com.llmforge.optimization.api.OptimizationDtos;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OptimizationService {
    private final ModelService models;
    private final AiEngineClient engine;
    private final Path dataRoot;

    public OptimizationService(ModelService models, AiEngineClient engine,
                               @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.models = models;
        this.engine = engine;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
    }

    public JsonNode validate(OptimizationDtos.ValidateRequest request) {
        if (dataRoot == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Set LLMFORGE_DATA_DIR first.");
        try {
            Path root = dataRoot.toAbsolutePath().normalize().toRealPath();
            Path model = Path.of(models.getEntity(request.artifactId()).getStoragePath()).toRealPath();
            if (!model.startsWith(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Model path is outside the configured data directory.");
            Map<String, Object> output = Map.of("dir", "models/optimized", "filename", request.output().filename(), "overwrite", request.output().overwrite());
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("path", root.relativize(model).toString());
            payload.put("engine_id", request.engineId());
            payload.put("operation_id", request.operationId());
            payload.put("config", request.config() == null ? Map.of() : request.config());
            payload.put("output", output);
            return engine.validateOperation(payload);
        } catch (IOException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Model file is not accessible under the data directory.", ex);
        }
    }
}
