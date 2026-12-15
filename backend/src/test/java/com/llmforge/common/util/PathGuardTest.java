package com.llmforge.common.util;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PathGuardTest {
    @TempDir Path root;

    @Test
    void acceptsExistingFilesInsideDataRoot() throws Exception {
        Path model = Files.writeString(root.resolve("tiny.gguf"), "fixture");
        assertEquals(model.toRealPath(), PathGuard.resolveExisting(root, "tiny.gguf"));
    }

    @Test
    void rejectsTraversalAndAbsolutePaths() throws Exception {
        Path outside = Files.createTempFile("outside-model", ".gguf");
        assertThrows(IllegalArgumentException.class, () -> PathGuard.resolveExisting(root, "..\\" + outside.getFileName()));
        assertThrows(IllegalArgumentException.class, () -> PathGuard.resolveExisting(root, outside.toString()));
    }
}
