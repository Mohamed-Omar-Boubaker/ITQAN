package com.llmforge.benchmark.infrastructure;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import com.llmforge.benchmark.domain.BenchmarkRun;

public interface BenchmarkRunRepository extends JpaRepository<BenchmarkRun, UUID> {
    boolean existsByJob_Id(UUID jobId);
}
