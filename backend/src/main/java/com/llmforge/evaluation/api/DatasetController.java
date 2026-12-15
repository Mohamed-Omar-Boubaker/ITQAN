package com.llmforge.evaluation.api;

import java.util.List;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.evaluation.application.DatasetService;
import com.llmforge.evaluation.application.DatasetService.DatasetView;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.bind.annotation.RequestPart;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/evaluations/datasets")
public class DatasetController {
    private final DatasetService datasets;
    public DatasetController(DatasetService datasets) { this.datasets = datasets; }

    public record RegisterDatasetRequest(@NotBlank String path) { }

    @GetMapping public List<DatasetView> list() { return datasets.list(); }
    @PostMapping @ResponseStatus(HttpStatus.CREATED)
    public DatasetView register(@Valid @RequestBody RegisterDatasetRequest request) { return datasets.register(request.path()); }

    @PostMapping(path = "/upload", consumes = "multipart/form-data")
    @ResponseStatus(HttpStatus.CREATED)
    public DatasetView upload(@RequestPart("file") MultipartFile file) { return datasets.upload(file); }
}
