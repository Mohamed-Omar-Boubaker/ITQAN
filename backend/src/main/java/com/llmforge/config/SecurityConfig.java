package com.llmforge.config;

import java.util.List;
import java.util.ArrayList;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.AnonymousAuthenticationFilter;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import com.llmforge.common.error.TraceIdFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.beans.factory.annotation.Value;

/**
 * LLMForge is a single-user local application. It binds to loopback and permits
 * only its own browser origins; it does not provide cloud authentication.
 */
@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain localUiSecurity(HttpSecurity http, TraceIdFilter traceIdFilter, LocalOriginFilter originFilter,
                                        CorsConfigurationSource corsConfigurationSource) throws Exception {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource))
                .csrf(csrf -> csrf.disable())
                .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
                .addFilterBefore(originFilter, SecurityContextHolderFilter.class)
                .addFilterBefore(traceIdFilter, AnonymousAuthenticationFilter.class)
                .build();
    }

    @Bean
    TraceIdFilter traceIdFilter() { return new TraceIdFilter(); }

    @Bean
    LocalOriginFilter localOriginFilter() { return new LocalOriginFilter(); }

    @Bean
    FilterRegistrationBean<TraceIdFilter> disableContainerRegistration(TraceIdFilter filter) {
        FilterRegistrationBean<TraceIdFilter> registration = new FilterRegistrationBean<>(filter);
        registration.setEnabled(false);
        return registration;
    }

    @Bean
    FilterRegistrationBean<LocalOriginFilter> disableOriginContainerRegistration(LocalOriginFilter filter) {
        FilterRegistrationBean<LocalOriginFilter> registration = new FilterRegistrationBean<>(filter);
        registration.setEnabled(false);
        return registration;
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource(@Value("${server.port:8080}") String serverPort) {
        CorsConfiguration config = new CorsConfiguration();
        List<String> origins = new ArrayList<>(List.of(
                "http://127.0.0.1:5173", "http://localhost:5173",
                "http://127.0.0.1:8080", "http://localhost:8080"));
        origins.add("http://127.0.0.1:" + serverPort);
        origins.add("http://localhost:" + serverPort);
        config.setAllowedOrigins(origins.stream().distinct().toList());
        config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
        config.setAllowedHeaders(List.of("Content-Type", "Accept", "X-Trace-Id"));
        config.setAllowCredentials(false);
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
