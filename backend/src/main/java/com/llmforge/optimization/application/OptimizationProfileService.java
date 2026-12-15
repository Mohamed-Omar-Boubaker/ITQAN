package com.llmforge.optimization.application;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.llmforge.optimization.api.OptimizationProfileController;
import com.llmforge.optimization.domain.OptimizationProfile;
import com.llmforge.optimization.infrastructure.OptimizationProfileRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@Transactional
public class OptimizationProfileService {
    private final OptimizationProfileRepository profiles;
    public OptimizationProfileService(OptimizationProfileRepository profiles) { this.profiles = profiles; }

    @Transactional(readOnly = true)
    public List<OptimizationProfileController.Response> list() { return profiles.findAllByOrderByNameAsc().stream().map(OptimizationProfileService::response).toList(); }

    public OptimizationProfileController.Response create(OptimizationProfileController.Request request) {
        String name = cleanName(request.name());
        if (profiles.existsByNameIgnoreCase(name)) throw new ResponseStatusException(HttpStatus.CONFLICT, "A profile with this name already exists.");
        return response(profiles.save(OptimizationProfile.create(name, request.engine(), request.operation(), request.config())));
    }

    public OptimizationProfileController.Response update(UUID id, OptimizationProfileController.Request request) {
        OptimizationProfile existing = require(id);
        String name = cleanName(request.name());
        if (!existing.getName().equalsIgnoreCase(name) && profiles.existsByNameIgnoreCase(name)) throw new ResponseStatusException(HttpStatus.CONFLICT, "A profile with this name already exists.");
        existing.replace(name, request.engine(), request.operation(), request.config());
        return response(profiles.save(existing));
    }

    public OptimizationProfileController.Response duplicate(UUID id, String name) {
        OptimizationProfile source = require(id);
        return create(new OptimizationProfileController.Request(cleanName(name), source.getEngine(), source.getOperation(), source.getConfig()));
    }

    public void delete(UUID id) { profiles.delete(require(id)); }

    private OptimizationProfile require(UUID id) {
        return profiles.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Optimization profile was not found."));
    }
    private static String cleanName(String name) {
        String clean = name == null ? "" : name.trim();
        if (clean.isBlank() || clean.length() > 255) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Profile name must contain 1 to 255 characters.");
        return clean;
    }
    private static OptimizationProfileController.Response response(OptimizationProfile profile) {
        return new OptimizationProfileController.Response(profile.getId(), profile.getName(), profile.getEngine(), profile.getOperation(), Map.copyOf(profile.getConfig()), profile.getCreatedAt());
    }
}
