package com.llmforge.common.error;

import java.util.Map;

public record ApiError(String code, String message, Map<String, Object> details, String traceId) {
    public ApiError {
        details = details == null ? Map.of() : Map.copyOf(details);
        traceId = traceId == null ? "" : traceId;
    }
}
