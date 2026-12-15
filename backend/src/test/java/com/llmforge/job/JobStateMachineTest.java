package com.llmforge.job;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobStatus;
import com.llmforge.job.domain.JobType;
import org.junit.jupiter.api.Test;

class JobStateMachineTest {
    @Test
    void recordsProgressAndDoesNotReopenTerminalJobs() {
        Job job = Job.queued(UUID.randomUUID(), JobType.OPTIMIZE, null, "llamacpp", "quantize", Map.of());
        assertEquals(JobStatus.QUEUED, job.getStatus());
        job.sync(JobStatus.RUNNING, new BigDecimal("25.50"), "Quantizing", Instant.now(), null, null, null, null);
        assertEquals(new BigDecimal("25.50"), job.getProgress());
        job.sync(JobStatus.SUCCEEDED, new BigDecimal("100.00"), "Done", null, Instant.now(), null, null, Map.of("kind", "optimized"));
        job.sync(JobStatus.RUNNING, BigDecimal.ZERO, "Bad stale update", null, null, null, null, null);
        assertEquals(JobStatus.SUCCEEDED, job.getStatus());
        assertEquals("Done", job.getStage());
    }
}
