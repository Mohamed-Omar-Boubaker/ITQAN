package com.llmforge.analytics.infrastructure;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import com.llmforge.analytics.domain.Experiment;

public interface ExperimentRepository extends JpaRepository<Experiment, UUID> {
    @EntityGraph(attributePaths = {"artifacts", "artifacts.artifact"})
    List<Experiment> findAllByOrderByCreatedAtDesc();

    @Override
    @EntityGraph(attributePaths = {"artifacts", "artifacts.artifact"})
    Optional<Experiment> findById(UUID id);
}
