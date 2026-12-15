package com.llmforge.job.infrastructure;

import java.util.Collection;
import java.util.List;
import java.util.UUID;

import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.repository.query.Param;

public interface JobRepository extends JpaRepository<Job, UUID> {
    List<Job> findTop100ByOrderByCreatedAtDesc();
    List<Job> findAllByStatusIn(Collection<JobStatus> statuses);

    @Modifying
    @org.springframework.data.jpa.repository.Query(value = "DELETE FROM experiment_job WHERE job_id IN (:ids)", nativeQuery = true)
    int deleteExperimentLinks(@Param("ids") Collection<UUID> ids);
}
