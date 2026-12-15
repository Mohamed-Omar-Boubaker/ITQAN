package com.llmforge.common.util;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Resolves user supplied relative paths beneath one configured data root. */
public final class PathGuard {
    private PathGuard() { }

    public static Path resolveExisting(Path root, String userPath) throws IOException {
        if (root == null || userPath == null || userPath.isBlank()) {
            throw new IllegalArgumentException("A data root and relative path are required.");
        }
        Path dataRoot = root.toAbsolutePath().normalize();
        Path relative = Path.of(userPath);
        if (relative.isAbsolute()) throw new IllegalArgumentException("Absolute paths are not accepted.");
        Path candidate = dataRoot.resolve(relative).normalize();
        if (!candidate.startsWith(dataRoot)) throw new IllegalArgumentException("Path escapes the configured data directory.");
        Path realRoot = dataRoot.toRealPath();
        Path realPath = candidate.toRealPath();
        if (!realPath.startsWith(realRoot)) throw new IllegalArgumentException("Path resolves outside the configured data directory.");
        if (!Files.isRegularFile(realPath) && !Files.isDirectory(realPath)) {
            throw new IllegalArgumentException("Path must refer to a regular model file or directory.");
        }
        return realPath;
    }
}
