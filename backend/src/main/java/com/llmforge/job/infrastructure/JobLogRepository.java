package com.llmforge.job.infrastructure;

import java.util.List;
import java.util.UUID;

import com.llmforge.job.domain.JobLog;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface JobLogRepository extends JpaRepository<JobLog, Long> {
    List<JobLog> findByJob_IdAndIdGreaterThanOrderByIdAsc(UUID jobId, long after, Pageable pageable);
}
