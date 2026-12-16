package com.llmforge.ollama.application;

import com.fasterxml.jackson.databind.JsonNode;
import com.llmforge.ai.client.AiEngineClient;
import com.llmforge.job.api.JobDtos;
import com.llmforge.job.application.JobService;
import org.springframework.stereotype.Service;

@Service
public class OllamaService {
    private final AiEngineClient engine;
    private final JobService jobs;

    public OllamaService(AiEngineClient engine, JobService jobs) { this.engine = engine; this.jobs = jobs; }
    public JsonNode status() { return engine.ollamaStatus(); }
    public JsonNode models() { return engine.ollamaModels(); }
    public JsonNode show(String name) { return engine.ollamaShow(name); }
    public JsonNode preview(String name) { return engine.ollamaPreview(name); }
    public JobDtos.Summary pull(String name) { return jobs.submitOllamaPull(name); }
}
