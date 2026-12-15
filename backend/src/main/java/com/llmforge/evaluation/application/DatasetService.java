package com.llmforge.evaluation.application;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;

import com.llmforge.evaluation.domain.Dataset;
import com.llmforge.evaluation.infrastructure.DatasetRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DatasetService {
    private static final long MAX_DATASET_BYTES = 256L * 1024 * 1024;
    private final DatasetRepository datasets;
    private final Path dataRoot;

    public DatasetService(DatasetRepository datasets, @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.datasets = datasets;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
    }

    @Transactional
    public List<DatasetView> list() {
        Path root = requireRoot();
        Path folder = root.resolve("datasets");
        try {
            Files.createDirectories(folder);
            Path realFolder = folder.toRealPath();
            if (!realFolder.startsWith(root)) throw new IOException("Dataset folder resolves outside the configured data directory.");
            try (Stream<Path> children = Files.list(realFolder)) {
                for (Path file : children.filter(Files::isRegularFile).toList()) {
                    String extension = extension(file);
                    if (extension.equals("jsonl") || extension.equals("txt")) {
                        try { registerFile(root, file); }
                        catch (IOException ex) {
                            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,
                                    "Dataset '" + file.getFileName() + "' could not be cataloged: " + ex.getMessage(), ex);
                        }
                    }
                }
            }
            return datasets.findAllByOrderByCreatedAtDesc().stream()
                    .filter(dataset -> availableUnder(root, dataset))
                    .map(this::toView).toList();
        } catch (IOException ex) {
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "Could not scan the configured datasets folder.", ex);
        }
    }

    @Transactional
    public DatasetView register(String relativePath) {
        if (relativePath == null || relativePath.isBlank()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a dataset path.");
        Path root = requireRoot();
        try {
            Path candidate = Path.of(relativePath.trim());
            if (candidate.isAbsolute()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Dataset path must be relative to the data directory.");
            Path file = root.resolve(candidate).normalize().toRealPath();
            if (!file.startsWith(root) || !Files.isRegularFile(file)) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Dataset must be a file inside the configured data directory.");
            String extension = extension(file);
            if (!extension.equals("jsonl") && !extension.equals("txt")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Supported evaluation datasets are .jsonl and .txt files.");
            return toView(registerFile(root, file));
        } catch (ResponseStatusException ex) { throw ex; }
        catch (IOException | InvalidPathException ex) { throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unable to read that dataset safely.", ex); }
    }

    @Transactional
    public DatasetView upload(MultipartFile upload) {
        if (upload == null || upload.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a non-empty dataset file.");
        if (upload.getSize() > MAX_DATASET_BYTES) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Dataset uploads are limited to 256 MiB.");
        String safeName = safeFilename(upload.getOriginalFilename());
        String extension = extension(Path.of(safeName));
        if (!extension.equals("jsonl") && !extension.equals("txt")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Upload a .jsonl or .txt dataset.");

        Path root = requireRoot();
        Path folder = root.resolve("datasets");
        Path temporary = null;
        Path destination = null;
        boolean published = false;
        try {
            Files.createDirectories(folder);
            Path realFolder = folder.toRealPath();
            if (!realFolder.startsWith(root)) throw new IOException("Dataset folder resolves outside the configured data directory.");
            temporary = realFolder.resolve(".upload-" + UUID.randomUUID() + ".part");
            String destinationName = uniqueFilename(realFolder, safeName);
            destination = realFolder.resolve(destinationName);
            long copied = copyBounded(upload.getInputStream(), temporary);
            if (copied == 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Choose a non-empty dataset file.");
            Files.move(temporary, destination);
            published = true;
            return toView(registerFile(root, destination));
        } catch (ResponseStatusException ex) {
            deleteUploadFiles(temporary, published ? destination : null); throw ex;
        } catch (IOException ex) {
            deleteUploadFiles(temporary, published ? destination : null);
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "The uploaded dataset could not be safely stored or read.", ex);
        } catch (RuntimeException ex) {
            deleteUploadFiles(temporary, published ? destination : null);
            throw ex;
        }
    }

    private static long copyBounded(InputStream input, Path temporary) throws IOException {
        long count = 0;
        try (input; OutputStream output = Files.newOutputStream(temporary, java.nio.file.StandardOpenOption.CREATE_NEW)) {
            byte[] buffer = new byte[64 * 1024]; int read;
            while ((read = input.read(buffer)) != -1) {
                count += read;
                if (count > MAX_DATASET_BYTES) throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, "Dataset uploads are limited to 256 MiB.");
                output.write(buffer, 0, read);
            }
        }
        return count;
    }

    private static String safeFilename(String original) {
        String supplied = original == null ? "" : original.replace('\\', '/');
        String leaf = supplied.substring(supplied.lastIndexOf('/') + 1);
        String cleaned = leaf.replaceAll("[^A-Za-z0-9._-]+", "-").replaceAll("^[.-]+", "");
        if (cleaned.isBlank() || cleaned.length() > 180) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Dataset filename is empty or too long.");
        return cleaned;
    }

    private static String uniqueFilename(Path folder, String safeName) {
        if (!Files.exists(folder.resolve(safeName))) return safeName;
        int dot = safeName.lastIndexOf('.');
        String stem = dot > 0 ? safeName.substring(0, dot) : safeName;
        String suffix = dot > 0 ? safeName.substring(dot) : "";
        return stem + "-" + UUID.randomUUID().toString().substring(0, 8) + suffix;
    }

    private static void deleteUploadFiles(Path temporary, Path destination) {
        if (temporary != null) try { Files.deleteIfExists(temporary); } catch (IOException ignored) { }
        if (destination != null) try { Files.deleteIfExists(destination); } catch (IOException ignored) { }
    }

    private Dataset registerFile(Path root, Path file) throws IOException {
        Path real = file.toRealPath();
        if (!real.startsWith(root) || !Files.isRegularFile(real)) throw new IOException("Dataset is outside the data directory.");
        String format = extension(real).equals("jsonl") ? "JSONL" : "TEXT";
        BasicFileAttributes before = Files.readAttributes(real, BasicFileAttributes.class);
        if (before.size() == 0 || before.size() > MAX_DATASET_BYTES) {
            throw new IOException("Dataset must be non-empty and no larger than 256 MiB.");
        }
        try (var input = Files.newInputStream(real)) {
            byte[] header = input.readNBytes(8192);
            for (byte value : header) if (value == 0) throw new IOException("Dataset appears to be binary, not UTF-8 text.");
        }
        String checksum = sha256(real);
        long lines;
        try (BufferedReader reader = Files.newBufferedReader(real, StandardCharsets.UTF_8)) { lines = reader.lines().filter(line -> !line.isBlank()).count(); }
        BasicFileAttributes after = Files.readAttributes(real, BasicFileAttributes.class);
        if (before.size() != after.size() || !before.lastModifiedTime().equals(after.lastModifiedTime())
                || (before.fileKey() != null && !before.fileKey().equals(after.fileKey()))) {
            throw new IOException("Dataset changed while LLMForge was recording its fingerprint.");
        }
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("size_bytes", before.size()); metadata.put("non_empty_lines", lines);
        metadata.put("last_modified", before.lastModifiedTime().toInstant().toString());
        String taskType = format.equals("JSONL") ? "MIXED" : "PERPLEXITY";
        Dataset current = datasets.findByStoragePath(real.toString()).orElse(null);
        if (current != null && checksum.equalsIgnoreCase(current.getChecksum())) return current;
        if (current != null) {
            current.refresh(real.getFileName().toString(), format, checksum, taskType, metadata);
            return current;
        }
        return datasets.save(Dataset.discovered(real.getFileName().toString(), format, real.toString(), checksum, taskType, metadata));
    }

    private Path requireRoot() {
        if (dataRoot == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Set LLMFORGE_DATA_DIR before managing datasets.");
        try { return dataRoot.toAbsolutePath().normalize().toRealPath(); }
        catch (IOException ex) { throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "The configured data directory is unavailable.", ex); }
    }

    private DatasetView toView(Dataset dataset) {
        Path root = requireRoot();
        String relative = root.relativize(Path.of(dataset.getStoragePath())).toString().replace('\\', '/');
        Map<String, Object> metadata = dataset.getMetadata();
        return new DatasetView(dataset.getId(), dataset.getName(), dataset.getFormat(), relative,
                dataset.getChecksum(), dataset.getTaskType(), number(metadata.get("size_bytes")),
                number(metadata.get("non_empty_lines")), String.valueOf(metadata.getOrDefault("last_modified", "")));
    }

    private static boolean availableUnder(Path root, Dataset dataset) {
        try {
            Path stored = Path.of(dataset.getStoragePath()).toRealPath();
            return stored.startsWith(root) && Files.isRegularFile(stored);
        } catch (IOException | InvalidPathException ex) { return false; }
    }

    private static long number(Object value) { return value instanceof Number n ? n.longValue() : 0; }

    private static String extension(Path path) {
        String name = path.getFileName().toString(); int dot = name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot + 1).toLowerCase(java.util.Locale.ROOT);
    }

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (var input = Files.newInputStream(path)) {
                byte[] buffer = new byte[1024 * 1024]; int read;
                while ((read = input.read(buffer)) != -1) digest.update(buffer, 0, read);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (java.security.NoSuchAlgorithmException ex) { throw new IllegalStateException(ex); }
    }

    public record DatasetView(UUID id, String name, String format, String path, String checksum,
                              String taskType, long sizeBytes, long examples, String modifiedAt) { }
}
