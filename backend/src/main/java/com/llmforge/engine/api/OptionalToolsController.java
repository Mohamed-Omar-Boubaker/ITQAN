package com.llmforge.engine.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.common.api.ApiPaths;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Relays consent-driven, allowlisted local optional-tool setup requests to the AI engine. */
@RestController
@RequestMapping(ApiPaths.API_V1 + "/tools")
public class OptionalToolsController {
    private final AiEngineClient engine;

    public OptionalToolsController(AiEngineClient engine) { this.engine = engine; }

    @GetMapping
    public JsonNode list() { return engine.tools(); }

    @PostMapping("/gptqmodel/install")
    public JsonNode installGptqModel() { return engine.installGptqModel(); }
}
