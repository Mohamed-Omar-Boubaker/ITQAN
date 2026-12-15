package com.llmforge.model;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.model.api.ModelDtos;
import com.llmforge.model.application.ModelImportService;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.web.server.ResponseStatusException;

class ModelImportServiceTest {
    @TempDir Path root;

    @Test
    void registersInspectedLocalModelWithChecksumAndFileMetadata() throws Exception {
        Path model = Files.writeString(root.resolve("tiny.gguf"), "model");
        ModelArtifactRepository repository = org.mockito.Mockito.mock(ModelArtifactRepository.class);
        AiEngineClient engine = org.mockito.Mockito.mock(AiEngineClient.class);
        when(repository.existsByStoragePath(model.toRealPath().toString())).thenReturn(false);
        when(engine.inspect("tiny.gguf")).thenReturn(new ObjectMapper().readTree("""
                {"format":"GGUF","complete":true,"findings":[],"name":"Tiny Test",
                 "architecture":"llama","parameter_count":42,"total_size_bytes":5,
                 "metadata":{"gguf_version":3},"files":[{"relative_path":"tiny.gguf","size_bytes":5,
                 "shard_index":null,"shard_count":null}]}
                """));
        when(repository.save(any(ModelArtifact.class))).thenAnswer(invocation -> invocation.getArgument(0));

        ModelDtos.Details result = new ModelImportService(repository, engine, root.toString())
                .importLocal(new ModelDtos.LocalImportRequest("tiny.gguf", null));

        String expectedHash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest("model".getBytes()));
        assertEquals("Tiny Test", result.displayName());
        assertEquals("GGUF", result.format());
        assertEquals(expectedHash, result.checksum());
        assertEquals(1, result.files().size());
        assertFalse(result.id().toString().isBlank());
        verify(engine).inspect("tiny.gguf");
        verify(repository).save(any(ModelArtifact.class));
    }

    @Test
    void refusesPathsOutsideConfiguredRoot() throws Exception {
        AiEngineClient engine = org.mockito.Mockito.mock(AiEngineClient.class);
        ModelArtifactRepository repository = org.mockito.Mockito.mock(ModelArtifactRepository.class);
        assertThrows(ResponseStatusException.class, () -> new ModelImportService(repository, engine, root.toString())
                .importLocal(new ModelDtos.LocalImportRequest("..\\outside.gguf", null)));
    }
}
