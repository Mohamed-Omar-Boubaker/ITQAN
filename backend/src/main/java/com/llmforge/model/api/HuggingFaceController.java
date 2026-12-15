package com.llmforge.model.api;

import java.util.List;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.application.JobService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/huggingface")
public class HuggingFaceController {
    private final JobService jobs;
    public HuggingFaceController(JobService jobs) { this.jobs = jobs; }

    public record PreviewRequest(@NotBlank String repoId, String revision, List<String> files) { }
    public record DownloadRequest(@NotBlank String repoId, String revision, List<String> files,
                                  @Min(0) long confirmedTotalBytes, String destinationName) { }
    public record DownloadResponse(Object job, long totalBytes, String commitSha) { }

    @PostMapping("/preview")
    public JsonNode preview(@Valid @RequestBody PreviewRequest request) {
        return jobs.previewHubDownload(request.repoId(), request.revision(), request.files()).plan();
    }

    @PostMapping("/download")
    public ResponseEntity<DownloadResponse> download(@Valid @RequestBody DownloadRequest request) {
        JobService.HubDownload download = jobs.submitHubDownload(request.repoId(), request.revision(), request.files(),
                request.confirmedTotalBytes(), request.destinationName());
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(new DownloadResponse(download.job(), download.totalBytes(), download.commitSha()));
    }
}
