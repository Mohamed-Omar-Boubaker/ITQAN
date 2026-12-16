package com.llmforge.model.api;

import java.util.List;
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import jakarta.validation.Valid;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.model.application.ModelService;
import com.llmforge.model.application.ModelImportService;
import com.llmforge.ai.client.AiEngineClient;
import java.nio.file.Path;
import org.springframework.beans.factory.annotation.Value;
import com.fasterxml.jackson.databind.JsonNode;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/models")
public class ModelController {
    private final ModelService models;
    private final ModelImportService imports;
    private final AiEngineClient engine;
    private final Path dataRoot;

    public ModelController(ModelService models, ModelImportService imports, AiEngineClient engine,
                           @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.models = models;
        this.imports = imports;
        this.engine = engine;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
    }

    public record OllamaImportRequest(@NotBlank String name) { }

    @GetMapping
    public List<ModelDtos.Summary> list() {
        return models.listReady();
    }

    @DeleteMapping
    public ResponseEntity<Void> delete(@RequestBody List<UUID> ids) {
        models.deleteArtifacts(ids);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/{id}")
    public ModelDtos.Details get(@PathVariable("id") UUID id) {
        return models.get(id);
    }

    @GetMapping("/{id}/lineage")
    public List<ModelDtos.LineageNode> lineage(@PathVariable("id") UUID id) { return models.lineage(id); }

    @GetMapping("/{id}/compatibility")
    public JsonNode compatibility(@PathVariable("id") UUID id) throws java.io.IOException {
        if (dataRoot == null) throw new org.springframework.web.server.ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Set LLMFORGE_DATA_DIR first.");
        var artifact = models.getEntity(id);
        Path root = dataRoot.toAbsolutePath().normalize().toRealPath();
        Path model = Path.of(artifact.getStoragePath()).toRealPath();
        if (!model.startsWith(root)) throw new org.springframework.web.server.ResponseStatusException(HttpStatus.FORBIDDEN, "Model path is outside the configured data directory.");
        return engine.compatibility(root.relativize(model).toString());
    }

    @PostMapping("/import")
    public ResponseEntity<ModelDtos.Details> importLocal(@Valid @RequestBody ModelDtos.LocalImportRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(imports.importLocal(request));
    }

    @PostMapping("/import-ollama")
    public ResponseEntity<ModelDtos.Details> importOllama(@Valid @RequestBody OllamaImportRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(imports.importOllama(request.name()));
    }
}
