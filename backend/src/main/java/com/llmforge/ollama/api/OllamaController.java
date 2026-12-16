package com.llmforge.ollama.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.api.JobDtos;
import com.llmforge.ollama.application.OllamaService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/ollama")
public class OllamaController {
    private final OllamaService ollama;
    public OllamaController(OllamaService ollama) { this.ollama = ollama; }

    public record NameRequest(@NotBlank String name) { }
    public record PullRequest(@NotBlank String name, boolean confirmed) { }

    @GetMapping("/status") public JsonNode status() { return ollama.status(); }
    @GetMapping("/models") public JsonNode models() { return ollama.models(); }
    @PostMapping("/show") public JsonNode show(@Valid @RequestBody NameRequest request) { return ollama.show(request.name()); }
    @PostMapping("/preview") public JsonNode preview(@Valid @RequestBody NameRequest request) { return ollama.preview(request.name()); }
    @PostMapping("/pull") public ResponseEntity<JobDtos.Summary> pull(@Valid @RequestBody PullRequest request) {
        if (!request.confirmed()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Preview the model and confirm its download first.");
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(ollama.pull(request.name()));
    }
}
