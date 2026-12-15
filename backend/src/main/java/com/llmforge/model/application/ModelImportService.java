package com.llmforge.model.application;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.common.util.PathGuard;
import com.llmforge.model.api.ModelDtos;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.domain.ModelFile;
import com.llmforge.model.domain.ModelFormat;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ModelImportService {
    private final ModelArtifactRepository artifacts;
    private final AiEngineClient engine;
    private final Path dataRoot;

    public ModelImportService(ModelArtifactRepository artifacts, AiEngineClient engine,
                              @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.artifacts = artifacts;
        this.engine = engine;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
    }

    @Transactional
    public ModelDtos.Details importLocal(ModelDtos.LocalImportRequest request) {
        if (dataRoot == null) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Set LLMFORGE_DATA_DIR before importing models.");
        }
        try {
            Path path = PathGuard.resolveExisting(dataRoot, request.path());
            String rootRelative = dataRoot.toAbsolutePath().normalize().toRealPath()
                    .relativize(path).toString();
            if (artifacts.existsByStoragePath(path.toString())) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "This path is already registered.");
            }

            JsonNode info = engine.inspect(rootRelative);
            if (!info.path("complete").asBoolean(false) || hasErrors(info.path("findings"))) {
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,
                        "The model is incomplete or failed format validation. Inspect its findings before importing.");
            }

            ModelFormat format;
            try {
                format = ModelFormat.valueOf(info.path("format").asText("UNKNOWN"));
            } catch (IllegalArgumentException ex) {
                format = ModelFormat.UNKNOWN;
            }
            List<JsonNode> files = new ArrayList<>();
            info.path("files").forEach(files::add);
            if (files.isEmpty() && Files.isRegularFile(path)) {
                files.add(com.fasterxml.jackson.databind.node.JsonNodeFactory.instance.objectNode()
                        .put("relative_path", path.getFileName().toString()).put("size_bytes", Files.size(path)));
            }

            List<ImportedFile> importedFiles = new ArrayList<>();
            for (JsonNode file : files) {
                String relative = file.path("relative_path").asText("");
                Path source = resolveInspectedFile(path, relative);
                if (!Files.isRegularFile(source)) throw new IOException("Inspected model file is missing: " + relative);
                importedFiles.add(new ImportedFile(relative, Files.size(source), sha256(source),
                        nullableInt(file, "shard_index"), nullableInt(file, "shard_count")));
            }

            long size = info.path("total_size_bytes").asLong(importedFiles.stream().mapToLong(ImportedFile::size).sum());
            String checksum = combinedChecksum(importedFiles);
            String displayName = request.displayName() == null || request.displayName().isBlank()
                    ? info.path("name").asText(path.getFileName().toString()) : request.displayName().trim();
            Map<String, Object> metadata = new LinkedHashMap<>();
            if (info.path("metadata").isObject()) info.path("metadata").fields().forEachRemaining(entry -> metadata.put(entry.getKey(), entry.getValue()));
            for (String field : List.of("model_type", "precision", "context_length", "shard_count", "multimodal",
                    "adapter_only", "tokenizer_present", "config_present", "license")) {
                JsonNode value = info.get(field);
                if (value != null && !value.isNull()) metadata.put(field, value.isValueNode() ? value.asText() : value);
            }

            ModelArtifact artifact = ModelArtifact.local(displayName, path.toString(), format,
                    nullableText(info, "architecture"), nullableLong(info, "parameter_count"), size,
                    nullableText(info, "quantization"), checksum, metadata);
            for (ImportedFile file : importedFiles) {
                artifact.addFile(ModelFile.of(artifact, file.relativePath(), file.size(), file.checksum(), file.shardIndex(), file.shardCount()));
            }
            return ModelDtos.Details.from(artifacts.save(artifact));
        } catch (ResponseStatusException ex) {
            throw ex;
        } catch (IllegalArgumentException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, ex.getMessage(), ex);
        } catch (IOException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unable to read model files safely.", ex);
        }
    }

    private static Path resolveInspectedFile(Path modelRoot, String relativePath) throws IOException {
        if (relativePath.isBlank()) throw new IOException("Model inspection returned an empty file path.");
        Path root = Files.isDirectory(modelRoot) ? modelRoot : modelRoot.getParent();
        if (root == null) throw new IOException("Model path has no parent directory.");
        Path relative = Path.of(relativePath);
        if (relative.isAbsolute()) throw new IOException("Model inspection returned an absolute file path.");
        Path candidate = root.resolve(relative).normalize();
        Path realRoot = root.toRealPath();
        Path realFile = candidate.toRealPath();
        if (!realFile.startsWith(realRoot)) throw new IOException("A model shard resolves outside its model directory.");
        return realFile;
    }

    private static boolean hasErrors(JsonNode findings) {
        if (!findings.isArray()) return false;
        for (JsonNode finding : findings) if ("error".equalsIgnoreCase(finding.path("level").asText())) return true;
        return false;
    }

    private static String sha256(Path file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (var input = Files.newInputStream(file)) {
                byte[] buffer = new byte[1024 * 1024];
                int read;
                while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable.", impossible);
        }
    }

    private static String combinedChecksum(List<ImportedFile> files) {
        if (files.size() == 1) return files.getFirst().checksum();
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            files.stream().sorted(java.util.Comparator.comparing(ImportedFile::relativePath)).forEach(file -> {
                digest.update(file.relativePath().getBytes(java.nio.charset.StandardCharsets.UTF_8));
                digest.update((byte) 0);
                digest.update(HexFormat.of().parseHex(file.checksum()));
            });
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 is unavailable.", impossible);
        }
    }

    private static String nullableText(JsonNode node, String key) {
        JsonNode value = node.get(key);
        return value == null || value.isNull() || value.asText().isBlank() ? null : value.asText();
    }
    private static Long nullableLong(JsonNode node, String key) {
        JsonNode value = node.get(key);
        return value == null || value.isNull() ? null : value.asLong();
    }
    private static Integer nullableInt(JsonNode node, String key) {
        JsonNode value = node.get(key);
        return value == null || value.isNull() ? null : value.asInt();
    }
    private record ImportedFile(String relativePath, long size, String checksum, Integer shardIndex, Integer shardCount) { }
}
