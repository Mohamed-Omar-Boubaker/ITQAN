package com.llmforge.job.application;

import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import com.llmforge.job.api.JobDtos;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@Component
public class JobEventPublisher {
    private final Set<SseEmitter> clients = ConcurrentHashMap.newKeySet();

    public SseEmitter subscribe() {
        SseEmitter emitter = new SseEmitter(0L);
        clients.add(emitter);
        emitter.onCompletion(() -> clients.remove(emitter));
        emitter.onTimeout(() -> clients.remove(emitter));
        emitter.onError(ignored -> clients.remove(emitter));
        return emitter;
    }

    public void publish(JobDtos.Summary summary) {
        for (SseEmitter client : clients) {
            try { client.send(SseEmitter.event().name("job").data(summary)); }
            catch (IOException | IllegalStateException ex) {
                clients.remove(client);
                client.completeWithError(ex);
            }
        }
    }
}
