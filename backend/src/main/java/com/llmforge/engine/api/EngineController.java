package com.llmforge.engine.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.common.api.ApiPaths;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/engines")
public class EngineController {
    private final AiEngineClient engine;

    public EngineController(AiEngineClient engine) { this.engine = engine; }

    @GetMapping("/capabilities")
    public JsonNode capabilities() { return engine.capabilities(); }
}
