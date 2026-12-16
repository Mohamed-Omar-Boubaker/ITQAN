package com.llmforge;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.llmforge.model.domain.ModelArtifact;
import com.llmforge.model.domain.ModelFormat;
import com.llmforge.model.infrastructure.ModelArtifactRepository;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;

@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class LlmForgeApplicationTests {
    @Autowired
    private MockMvc mvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private ModelArtifactRepository artifacts;

    @Test
    void contextStartsWithLocalTestConfiguration() {
        // The test profile generates an ephemeral H2 schema from the entity model;
        // production schema evolution remains PostgreSQL/Flyway-owned.
    }

    @Test
    void healthReportsRealDatabaseAndEngineState() throws Exception {
        mvc.perform(get("/api/v1/system/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("DEGRADED"))
                .andExpect(jsonPath("$.components.database.status").value("UP"))
                .andExpect(jsonPath("$.components.aiEngine.status").value("DOWN"));
    }

    @Test
    void allowsLocalUiOriginAndBlocksUnrelatedWebsites() throws Exception {
        mvc.perform(get("/api/v1/system/health").header("Origin", "http://127.0.0.1:8080"))
                .andExpect(status().isOk())
                .andExpect(header().exists("X-Trace-Id"));
        mvc.perform(get("/api/v1/system/health").header("Origin", "https://attacker.example"))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").value("ORIGIN_REJECTED"));
    }

    @Test
    void directJobLinksServeTheReactAppShell() throws Exception {
        mvc.perform(get("/jobs/c470f5f0-a23b-42f7-b8cd-8856429b52e6"))
                .andExpect(status().isOk())
                .andExpect(forwardedUrl("/index.html"));
    }

    @Test
    void experimentsPersistNotesArtifactRolesAndSupportCrud() throws Exception {
        ModelArtifact artifact = artifacts.saveAndFlush(ModelArtifact.local("Test model", "C:/llmforge-test/model.gguf",
                ModelFormat.GGUF, "test", 1000L, 1024L, "Q4_K_M", "test-checksum", java.util.Map.of()));
        String body = """
                {"name":"Quantization study","notes":"Initial note","artifacts":[{"artifactId":"%s","role":"CANDIDATE"}]}
                """.formatted(artifact.getId());
        String created = mvc.perform(post("/api/v1/experiments").contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.name").value("Quantization study"))
                .andExpect(jsonPath("$.notes").value("Initial note"))
                .andExpect(jsonPath("$.artifacts[0].role").value("CANDIDATE"))
                .andExpect(jsonPath("$.artifacts[0].displayName").value("Test model"))
                .andReturn().getResponse().getContentAsString();
        JsonNode response = objectMapper.readTree(created);
        String experimentId = response.path("id").asText();

        mvc.perform(get("/api/v1/experiments/{id}", experimentId))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.artifacts[0].artifactId").value(artifact.getId().toString()));

        String updated = """
                {"name":"Quantization study v2","notes":"Updated note","artifacts":[{"artifactId":"%s","role":"BASELINE"}]}
                """.formatted(artifact.getId());
        mvc.perform(put("/api/v1/experiments/{id}", experimentId).contentType(MediaType.APPLICATION_JSON).content(updated))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("Quantization study v2"))
                .andExpect(jsonPath("$.artifacts[0].role").value("BASELINE"));

        mvc.perform(delete("/api/v1/experiments/{id}", experimentId)).andExpect(status().isNoContent());
        mvc.perform(get("/api/v1/experiments/{id}", experimentId)).andExpect(status().isNotFound())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON));
    }
}
