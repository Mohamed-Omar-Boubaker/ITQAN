package com.llmforge.settings.infrastructure;

import org.springframework.data.jpa.repository.JpaRepository;
import com.llmforge.settings.domain.ApplicationSetting;

public interface ApplicationSettingRepository extends JpaRepository<ApplicationSetting, String> { }
