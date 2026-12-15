package com.llmforge.settings.api;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.settings.application.SettingsService;
import com.llmforge.settings.application.SettingsService.WorkflowPreferences;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/settings")
public class SettingsController {
    private final SettingsService settings;
    public SettingsController(SettingsService settings) { this.settings = settings; }

    public record WorkflowPreferencesRequest(
            @Min(128) @Max(131072) int evaluationContextLength,
            @Min(1) @Max(4096) int evaluationMaxNewTokens,
            @Min(1) @Max(256) int evaluationThreads,
            @Min(0) @Max(2000) int evaluationMaxExamples,
            @Min(128) @Max(131072) int benchmarkContextLength,
            @Min(1) @Max(4096) int benchmarkMaxNewTokens,
            @Min(1) @Max(100) int benchmarkRepetitions,
            @Min(0) @Max(10) int benchmarkWarmups) {
        WorkflowPreferences toDomain() {
            return new WorkflowPreferences(evaluationContextLength, evaluationMaxNewTokens, evaluationThreads,
                    evaluationMaxExamples, benchmarkContextLength, benchmarkMaxNewTokens,
                    benchmarkRepetitions, benchmarkWarmups);
        }
    }

    @GetMapping("/preferences")
    public WorkflowPreferences getPreferences() { return settings.preferences(); }

    @PutMapping("/preferences")
    public WorkflowPreferences savePreferences(@Valid @RequestBody WorkflowPreferencesRequest request) {
        return settings.save(request.toDomain());
    }
}
