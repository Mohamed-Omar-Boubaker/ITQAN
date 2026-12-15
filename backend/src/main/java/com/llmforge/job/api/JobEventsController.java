package com.llmforge.job.api;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.job.application.JobEventPublisher;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/jobs")
public class JobEventsController {
    private final JobEventPublisher events;

    public JobEventsController(JobEventPublisher events) { this.events = events; }

    @GetMapping(path = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter events() { return events.subscribe(); }
}
