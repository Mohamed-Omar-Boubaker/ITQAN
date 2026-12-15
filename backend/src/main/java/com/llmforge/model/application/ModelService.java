package com.llmforge.model.application;

import java.util.List;
import java.util.UUID;
import java.nio.file.Path;
import java.nio.file.Files;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.server.ResponseStatusException;

import com.llmforge.model.api.ModelDtos;
import com.llmforge.model.domain.ArtifactStatus;
import com.llmforge.model.infrastructure.ModelArtifactRepository;

@Service
@Transactional(readOnly = true)
public class ModelService {
    private final ModelArtifactRepository artifacts;
    private final JdbcTemplate jdbc;
    private final Path dataRoot;

    public ModelService(ModelArtifactRepository artifacts, JdbcTemplate jdbc,
                        @Value("${llmforge.data-dir:}") String dataDirectory) {
        this.artifacts = artifacts;
        this.jdbc = jdbc;
        this.dataRoot = dataDirectory == null || dataDirectory.isBlank() ? null : Path.of(dataDirectory);
    }

    public List<ModelDtos.Summary> listReady() {
        return artifacts.findAllByStatusOrderByCreatedAtDesc(ArtifactStatus.READY)
                .stream().map(ModelDtos.Summary::from).toList();
    }

    public ModelDtos.Details get(UUID id) {
        var artifact = getEntity(id);
        return ModelDtos.Details.from(artifact);
    }

    public List<ModelDtos.LineageNode> lineage(UUID id) {
        getEntity(id);
        List<com.llmforge.model.domain.ModelArtifact> all = artifacts.findAllByStatus(ArtifactStatus.READY);
        var byId = all.stream().collect(java.util.stream.Collectors.toMap(
                com.llmforge.model.domain.ModelArtifact::getId, artifact -> artifact));
        java.util.Set<UUID> included = new java.util.LinkedHashSet<>();
        UUID root = id;
        while (true) {
            var current = byId.get(root);
            if (current == null || current.getParentArtifact() == null
                    || !byId.containsKey(current.getParentArtifact().getId())) break;
            root = current.getParentArtifact().getId();
        }
        included.add(root);
        boolean changed;
        do {
            changed = false;
            for (var artifact : all) {
                if (!included.contains(artifact.getId()) && artifact.getParentArtifact() != null
                        && included.contains(artifact.getParentArtifact().getId())) {
                    included.add(artifact.getId());
                    changed = true;
                }
            }
        } while (changed);
        return included.stream().map(byId::get).filter(java.util.Objects::nonNull)
                .sorted(java.util.Comparator.comparing(com.llmforge.model.domain.ModelArtifact::getCreatedAt))
                .map(ModelDtos.LineageNode::from).toList();
    }

    public com.llmforge.model.domain.ModelArtifact getEntity(UUID id) {
        var artifact = artifacts.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Model artifact was not found."));
        if (artifact.getStatus() != ArtifactStatus.READY) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Model artifact is not ready for operations.");
        }
        return artifact;
    }

    @Transactional
    public void deleteArtifacts(List<UUID> requestedIds) {
        if (requestedIds == null || requestedIds.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Select at least one model to delete.");
        }
        List<UUID> ids = requestedIds.stream().distinct().toList();
        List<com.llmforge.model.domain.ModelArtifact> selected = artifacts.findAllById(ids);
        if (selected.size() != ids.size()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "One or more selected models were not found.");
        }
        if (dataRoot == null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "The local model directory is not configured.");
        Path root;
        try { root = dataRoot.toAbsolutePath().normalize().toRealPath(); }
        catch (IOException ex) { throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "The local model directory is unavailable.", ex); }

        Set<Path> filesToRemove = new LinkedHashSet<>();
        Set<Path> directoriesToPrune = new LinkedHashSet<>();
        for (var artifact : selected) {
            if (artifact.getSourceType() == com.llmforge.model.domain.SourceType.OLLAMA) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Ollama models are managed by Ollama. Remove them from the Ollama models page.");
            }
            if (artifacts.existsByParentArtifact_IdAndIdNotIn(artifact.getId(), ids)) {
                throw new ResponseStatusException(HttpStatus.CONFLICT,
                        "“" + artifact.getDisplayName() + "” has a derived model that is not selected. Select the derived model too or delete it first.");
            }
            if (isReferenced("SELECT EXISTS (SELECT 1 FROM job WHERE input_artifact_id = ?)", artifact.getId())) {
                throw new ResponseStatusException(HttpStatus.CONFLICT,
                        "“" + artifact.getDisplayName() + "” is still used by a job. Delete that job before deleting this model.");
            }
            collectSafeFiles(artifact, root, filesToRemove, directoriesToPrune);
        }

        // Analysis rows require an artifact foreign key. Remove model-specific history and
        // experiment memberships in the same transaction so users can delete imported models
        // without leaving the model library in a permanently blocked state.
        for (UUID id : ids) {
            jdbc.update("DELETE FROM evaluation_run WHERE artifact_id = ?", id);
            jdbc.update("DELETE FROM benchmark_run WHERE artifact_id = ?", id);
            jdbc.update("DELETE FROM experiment_artifact WHERE artifact_id = ?", id);
        }

        List<com.llmforge.model.domain.ModelArtifact> deleteOrder = new ArrayList<>(selected);
        deleteOrder.sort(Comparator.comparingInt(this::lineageDepth).reversed());
        deleteOrder.forEach(artifacts::delete);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() {
                filesToRemove.forEach(ModelService::deletePathQuietly);
                directoriesToPrune.stream().sorted(Comparator.comparingInt(Path::getNameCount).reversed())
                        .forEach(ModelService::deletePathQuietly);
            }
        });
    }

    private boolean isReferenced(String sql, UUID id) {
        return Boolean.TRUE.equals(jdbc.queryForObject(sql, Boolean.class, id));
    }

    private int lineageDepth(com.llmforge.model.domain.ModelArtifact artifact) {
        int depth = 0;
        var parent = artifact.getParentArtifact();
        while (parent != null && depth < 10_000) { depth++; parent = parent.getParentArtifact(); }
        return depth;
    }

    private static void collectSafeFiles(com.llmforge.model.domain.ModelArtifact artifact, Path root,
                                         Set<Path> files, Set<Path> directories) {
        Path primary = Path.of(artifact.getStoragePath()).toAbsolutePath().normalize();
        if (!primary.startsWith(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A model path is outside the configured model directory.");
        try {
            rejectSymlinkComponents(primary, root);
            Path base = Files.isDirectory(primary) ? primary : primary.getParent();
            if (base == null || !base.toRealPath().startsWith(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A model path is outside the configured model directory.");
            if (Files.isDirectory(primary)) directories.add(primary.toRealPath());
            if (Files.isRegularFile(primary)) files.add(primary.toRealPath());
            for (var file : artifact.getFiles()) {
                Path relative = Path.of(file.getRelativePath());
                if (relative.isAbsolute()) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A registered model file path is invalid.");
                Path candidate = base.resolve(relative).normalize();
                if (!candidate.startsWith(root)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A registered model file is outside the configured model directory.");
                rejectSymlinkComponents(candidate, root);
                if (!Files.exists(candidate)) continue;
                Path actual = candidate.toRealPath();
                if (!actual.startsWith(root) || !Files.isRegularFile(actual)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "A registered model file is outside the configured model directory.");
                files.add(actual);
                Path folder = actual.getParent();
                while (folder != null && !folder.equals(base.getParent()) && folder.startsWith(base)) {
                    directories.add(folder);
                    if (folder.equals(base)) break;
                    folder = folder.getParent();
                }
            }
        } catch (IOException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Could not safely resolve the selected model files.", ex);
        }
    }

    private static void rejectSymlinkComponents(Path candidate, Path root) {
        Path current = root;
        for (Path part : root.relativize(candidate)) {
            current = current.resolve(part);
            if (Files.isSymbolicLink(current)) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Model files cannot be removed through symbolic links.");
            }
        }
    }

    private static void deletePathQuietly(Path path) {
        try { Files.deleteIfExists(path); } catch (IOException ignored) { /* Leave non-empty or locked folders for manual cleanup. */ }
    }
}
