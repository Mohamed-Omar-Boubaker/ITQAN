package com.llmforge.settings.application;

import java.util.Map;

import com.llmforge.settings.domain.ApplicationSetting;
import com.llmforge.settings.infrastructure.ApplicationSettingRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SettingsService {
    private static final String PREFERENCES_KEY = "workflow_preferences";
    private final ApplicationSettingRepository settings;

    public SettingsService(ApplicationSettingRepository settings) { this.settings = settings; }

    @Transactional(readOnly = true)
    public WorkflowPreferences preferences() {
        return settings.findById(PREFERENCES_KEY).map(setting -> from(setting.getValue())).orElseGet(WorkflowPreferences::defaults);
    }

    @Transactional
    public WorkflowPreferences save(WorkflowPreferences preferences) {
        Map<String, Object> value = Map.of(
                "evaluationContextLength", preferences.evaluationContextLength(),
                "evaluationMaxNewTokens", preferences.evaluationMaxNewTokens(),
                "evaluationThreads", preferences.evaluationThreads(),
                "evaluationMaxExamples", preferences.evaluationMaxExamples(),
                "benchmarkContextLength", preferences.benchmarkContextLength(),
                "benchmarkMaxNewTokens", preferences.benchmarkMaxNewTokens(),
                "benchmarkRepetitions", preferences.benchmarkRepetitions(),
                "benchmarkWarmups", preferences.benchmarkWarmups());
        ApplicationSetting setting = settings.findById(PREFERENCES_KEY).orElseGet(() -> ApplicationSetting.of(PREFERENCES_KEY, value));
        setting.update(value);
        settings.save(setting);
        return preferences;
    }

    private static WorkflowPreferences from(Map<String, Object> value) {
        WorkflowPreferences defaults = WorkflowPreferences.defaults();
        return new WorkflowPreferences(
                number(value, "evaluationContextLength", defaults.evaluationContextLength()),
                number(value, "evaluationMaxNewTokens", defaults.evaluationMaxNewTokens()),
                number(value, "evaluationThreads", defaults.evaluationThreads()),
                number(value, "evaluationMaxExamples", defaults.evaluationMaxExamples()),
                number(value, "benchmarkContextLength", defaults.benchmarkContextLength()),
                number(value, "benchmarkMaxNewTokens", defaults.benchmarkMaxNewTokens()),
                number(value, "benchmarkRepetitions", defaults.benchmarkRepetitions()),
                number(value, "benchmarkWarmups", defaults.benchmarkWarmups()));
    }

    private static int number(Map<String, Object> value, String key, int fallback) {
        Object raw = value.get(key);
        return raw instanceof Number number ? number.intValue() : fallback;
    }

    public record WorkflowPreferences(int evaluationContextLength, int evaluationMaxNewTokens,
                                      int evaluationThreads, int evaluationMaxExamples,
                                      int benchmarkContextLength, int benchmarkMaxNewTokens,
                                      int benchmarkRepetitions, int benchmarkWarmups) {
        public static WorkflowPreferences defaults() { return new WorkflowPreferences(2048, 128, 4, 0, 2048, 128, 5, 1); }
    }
}
