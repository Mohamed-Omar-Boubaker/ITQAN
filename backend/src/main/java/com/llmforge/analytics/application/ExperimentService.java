package com.llmforge.analytics.application;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import com.llmforge.analytics.api.ExperimentDtos;
import com.llmforge.analytics.domain.Experiment;
import com.llmforge.analytics.domain.ExperimentArtifact;
import com.llmforge.analytics.infrastructure.ExperimentRepository;
import com.llmforge.job.api.JobDtos;
import com.llmforge.job.domain.Job;
import com.llmforge.job.domain.JobStatus;
import com.llmforge.job.domain.JobType;
import com.llmforge.job.infrastructure.JobRepository;
import com.llmforge.model.domain.ArtifactStatus;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.infrastructure.ModelArtifactRepository;

@Service
public class ExperimentService {
    private final ExperimentRepository experiments;
    private final ModelArtifactRepository artifacts;
    private final JobRepository jobs;

    public ExperimentService(ExperimentRepository experiments, ModelArtifactRepository artifacts, JobRepository jobs) {
        this.experiments = experiments;
        this.artifacts = artifacts;
        this.jobs = jobs;
    }

    @Transactional(readOnly = true)
    public List<ExperimentDtos.Summary> list() {
        return experiments.findAllByOrderByCreatedAtDesc().stream().map(this::toDto).toList();
    }

    @Transactional(readOnly = true)
    public ExperimentDtos.Summary get(UUID id) { return toDto(find(id)); }

    @Transactional(readOnly = true)
    public List<JobDtos.Summary> linkedJobs(UUID id) {
        return find(id).getJobs().stream().map(JobDtos.Summary::from).toList();
    }

    @Transactional
    public ExperimentDtos.Summary create(ExperimentDtos.SaveRequest request) {
        Experiment experiment = Experiment.create(cleanName(request.name()), cleanNotes(request.notes()));
        applyMembers(experiment, request.artifacts());
        applyJobs(experiment, request.jobIds());
        return toDto(experiments.save(experiment));
    }

    @Transactional
    public ExperimentDtos.Summary update(UUID id, ExperimentDtos.SaveRequest request) {
        Experiment experiment = find(id);
        experiment.update(cleanName(request.name()), cleanNotes(request.notes()));
        applyMembers(experiment, request.artifacts());
        applyJobs(experiment, request.jobIds());
        return toDto(experiment);
    }

    @Transactional
    public void delete(UUID id) { experiments.delete(find(id)); }

    private void applyMembers(Experiment experiment, List<ExperimentDtos.ArtifactRoleRequest> requested) {
        Map<UUID, String> roles = new LinkedHashMap<>();
        for (ExperimentDtos.ArtifactRoleRequest member : requested) {
            if (roles.putIfAbsent(member.artifactId(), member.role()) != null) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "An artifact can only appear once in an experiment.");
            }
        }
        Map<UUID, ModelArtifact> found = new LinkedHashMap<>();
        artifacts.findAllById(roles.keySet()).forEach(artifact -> found.put(artifact.getId(), artifact));
        if (found.size() != roles.size()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "One or more selected model artifacts were not found.");
        if (found.values().stream().anyMatch(artifact -> artifact.getStatus() != ArtifactStatus.READY)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Only ready model artifacts can be added to an experiment.");
        }
        experiment.replaceArtifacts(found, roles);
    }

    private void applyJobs(Experiment experiment, List<UUID> requested) {
        List<UUID> ids = requested == null ? List.of() : requested;
        if (ids.stream().distinct().count() != ids.size()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "An analysis job can only appear once in an experiment.");
        }
        Map<UUID, Job> found = new LinkedHashMap<>();
        jobs.findAllById(ids).forEach(job -> found.put(job.getId(), job));
        if (found.size() != ids.size()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "One or more analysis jobs were not found.");
        if (found.values().stream().anyMatch(job ->
                (job.getType() != JobType.EVALUATE && job.getType() != JobType.BENCHMARK)
                        || !job.getStatus().terminal())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Only completed evaluation or benchmark jobs can be linked to an experiment.");
        }
        experiment.replaceJobs(found.values());
    }

    private Experiment find(UUID id) {
        return experiments.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Experiment was not found."));
    }

    private ExperimentDtos.Summary toDto(Experiment experiment) {
        List<ExperimentDtos.ArtifactMember> members = new ArrayList<>();
        for (ExperimentArtifact link : experiment.getArtifacts()) {
            ModelArtifact artifact = link.getArtifact();
            members.add(new ExperimentDtos.ArtifactMember(artifact.getId(), artifact.getDisplayName(),
                    artifact.getFormat().name(), artifact.getKind(), link.getRole()));
        }
        return new ExperimentDtos.Summary(experiment.getId(), experiment.getName(), experiment.getNotes(),
                experiment.getCreatedAt(), experiment.getVersion(), members,
                experiment.getJobs().stream().map(Job::getId).toList());
    }

    private String cleanName(String value) {
        String name = value == null ? "" : value.trim();
        if (name.isBlank() || name.length() > 255) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Experiment name must contain 1 to 255 characters.");
        return name;
    }

    private String cleanNotes(String value) { return value == null || value.isBlank() ? null : value.trim(); }
}
