package com.llmforge.config;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ViewControllerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/** Serves the React app shell for direct visits and reloads of client-side routes. */
@Configuration
public class WebConfig implements WebMvcConfigurer {
    @Override
    public void addViewControllers(ViewControllerRegistry registry) {
        List.of("/models", "/models/{id}", "/import", "/ollama", "/optimize", "/jobs", "/jobs/{id}",
                "/evaluation", "/benchmarks", "/experiments", "/settings")
                .forEach(path -> registry.addViewController(path).setViewName("forward:/index.html"));
    }
}
