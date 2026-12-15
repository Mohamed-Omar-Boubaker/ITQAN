package com.llmforge.evaluation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

import com.llmforge.evaluation.application.DatasetService;
import com.llmforge.evaluation.domain.Dataset;
import com.llmforge.evaluation.infrastructure.DatasetRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

class DatasetServiceUploadTest {
    private static final long MAX_DATASET_BYTES = 256L * 1024 * 1024;

    @TempDir Path dataRoot;
    private DatasetRepository datasets;
    private DatasetService service;

    @BeforeEach
    void setUp() {
        datasets = mock(DatasetRepository.class);
        when(datasets.findByStoragePath(anyString())).thenReturn(Optional.empty());
        when(datasets.save(any(Dataset.class))).thenAnswer(call -> call.getArgument(0));
        service = new DatasetService(datasets, dataRoot.toString());
    }

    @Test
    void rejectsAnUploadOver256MibBeforeReadingOrWritingIt() throws Exception {
        MultipartFile oversized = mock(MultipartFile.class);
        when(oversized.isEmpty()).thenReturn(false);
        when(oversized.getSize()).thenReturn(MAX_DATASET_BYTES + 1);
        when(oversized.getOriginalFilename()).thenReturn("samples.jsonl");

        ResponseStatusException error = assertThrows(ResponseStatusException.class, () -> service.upload(oversized));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE, error.getStatusCode());
        verify(oversized, never()).getInputStream();
        verify(datasets, never()).save(any(Dataset.class));
        assertFalse(Files.exists(dataRoot.resolve("datasets")));
    }

    @Test
    void sanitizesNamesAndUsesUniqueDestinationsWithoutOverwriting() throws Exception {
        byte[] content = "hello local dataset\n".getBytes(StandardCharsets.UTF_8);
        MockMultipartFile first = new MockMultipartFile("file", "..\\private\\samples.jsonl", "application/jsonl", content);
        MockMultipartFile second = new MockMultipartFile("file", "samples.jsonl", "application/jsonl", content);

        var firstView = service.upload(first);
        var secondView = service.upload(second);

        assertEquals("datasets/samples.jsonl", firstView.path().replace('\\', '/'));
        assertTrue(secondView.path().matches("datasets/samples-[0-9a-f]{8}\\.jsonl"));
        assertTrue(Files.exists(dataRoot.resolve(firstView.path())));
        assertTrue(Files.exists(dataRoot.resolve(secondView.path())));
        assertEquals(content.length, Files.size(dataRoot.resolve(firstView.path())));
        assertEquals(content.length, Files.size(dataRoot.resolve(secondView.path())));
    }

    @Test
    void rejectsUnsupportedDatasetExtensions() {
        MockMultipartFile upload = new MockMultipartFile("file", "model.gguf", "application/octet-stream", new byte[] { 1 });

        ResponseStatusException error = assertThrows(ResponseStatusException.class, () -> service.upload(upload));

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
        verify(datasets, never()).save(any(Dataset.class));
    }
}
