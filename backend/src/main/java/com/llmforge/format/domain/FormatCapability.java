package com.llmforge.format.domain;

/** Detected file-format support. Executability is resolved separately for each artifact/runtime pair. */
public record FormatCapability(String format, String displayName, boolean inspectionSupported,
                               String executionScope) { }
