package com.llmforge.optimization.infrastructure;

import java.util.List;
import java.util.UUID;

import com.llmforge.optimization.domain.OptimizationProfile;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OptimizationProfileRepository extends JpaRepository<OptimizationProfile, UUID> {
    List<OptimizationProfile> findAllByOrderByNameAsc();
    boolean existsByNameIgnoreCase(String name);
}
