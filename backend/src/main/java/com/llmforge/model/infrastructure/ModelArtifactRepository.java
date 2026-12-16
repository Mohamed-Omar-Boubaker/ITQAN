package com.llmforge.model.infrastructure;

import java.util.List;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

import com.llmforge.model.domain.ArtifactStatus;
import com.llmforge.model.domain.ModelArtifact;

public interface ModelArtifactRepository extends JpaRepository<ModelArtifact, UUID> {
    List<ModelArtifact> findAllByStatusOrderByCreatedAtDesc(ArtifactStatus status);
    List<ModelArtifact> findAllByStatus(ArtifactStatus status);
    boolean existsByStoragePath(String storagePath);
    java.util.Optional<ModelArtifact> findByStoragePath(String storagePath);
    boolean existsByParentArtifact_IdAndIdNotIn(UUID parentId, java.util.Collection<UUID> excludedIds);
}
