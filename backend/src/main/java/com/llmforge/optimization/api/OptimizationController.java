package com.llmforge.optimization.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.common.api.ApiPaths;
import com.llmforge.optimization.application.OptimizationService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/optimizations")
public class OptimizationController {
    private final OptimizationService optimizations;

    public OptimizationController(OptimizationService optimizations) { this.optimizations = optimizations; }

    @PostMapping("/validate")
    public JsonNode validate(@Valid @RequestBody OptimizationDtos.ValidateRequest request) {
        return optimizations.validate(request);
    }
}
