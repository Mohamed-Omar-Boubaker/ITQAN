package com.llmforge.format.api;

import java.util.List;

import com.llmforge.common.api.ApiPaths;
import com.llmforge.format.application.FormatCapabilityService;
import com.llmforge.format.domain.FormatCapability;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping(ApiPaths.API_V1 + "/formats")
public class FormatController {
    private final FormatCapabilityService capabilities;

    public FormatController(FormatCapabilityService capabilities) { this.capabilities = capabilities; }

    @GetMapping("/capabilities")
    public List<FormatCapability> capabilities() { return capabilities.list(); }
}
