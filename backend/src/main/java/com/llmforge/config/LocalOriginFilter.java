package com.llmforge.config;

import java.io.IOException;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

/** Blocks browser writes initiated by unrelated websites while allowing local UI origins. */
public class LocalOriginFilter extends OncePerRequestFilter {
    private static final Pattern ALLOWED = Pattern.compile("^http://(?:127\\.0\\.0\\.1|localhost):(?:[1-9][0-9]{0,4})$");

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String origin = request.getHeader("Origin");
        if (origin != null && !ALLOWED.matcher(origin).matches()) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            response.setContentType("application/json");
            response.getWriter().write("{\"code\":\"ORIGIN_REJECTED\",\"message\":\"This local service accepts requests only from the LLMForge UI.\",\"details\":{},\"traceId\":\"\"}");
            return;
        }
        chain.doFilter(request, response);
    }
}
