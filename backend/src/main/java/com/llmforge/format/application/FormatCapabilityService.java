package com.llmforge.format.application;

import java.util.ArrayList;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.format.domain.FormatCapability;
import org.springframework.stereotype.Service;

@Service
public class FormatCapabilityService {
    private final AiEngineClient engine;

    public FormatCapabilityService(AiEngineClient engine) { this.engine = engine; }

    public List<FormatCapability> list() {
        JsonNode root = engine.capabilities();
        JsonNode formats = root == null ? null : root.path("formats");
        if (formats == null || !formats.isArray()) return List.of();
        List<FormatCapability> result = new ArrayList<>();
        for (JsonNode format : formats) {
            String id = format.path("format").asText("");
            if (id.isBlank()) continue;
            result.add(new FormatCapability(id, format.path("name").asText(id), true,
                    "Resolved for each artifact using its metadata and installed engine capabilities."));
        }
        return List.copyOf(result);
    }
}
