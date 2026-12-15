package com.llmforge.evaluation.infrastructure;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;
import com.llmforge.evaluation.domain.Dataset;

public interface DatasetRepository extends JpaRepository<Dataset, UUID> {
    Optional<Dataset> findByStoragePath(String storagePath);
    List<Dataset> findAllByOrderByCreatedAtDesc();
}
