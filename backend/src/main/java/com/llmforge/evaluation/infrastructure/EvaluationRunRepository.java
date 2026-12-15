package com.llmforge.evaluation.infrastructure;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import com.llmforge.evaluation.domain.EvaluationRun;

public interface EvaluationRunRepository extends JpaRepository<EvaluationRun, UUID> {
    boolean existsByJob_Id(UUID jobId);
}
