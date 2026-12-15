package com.llmforge.settings.domain;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Table;

@Entity
@Table(name = "application_setting")
public class ApplicationSetting {
    @Id @Column(name = "setting_key", length = 128) private String key;
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "value_json", nullable = false, columnDefinition = "jsonb")
    private Map<String, Object> value = new HashMap<>();
    @Column(name = "updated_at", nullable = false) private Instant updatedAt;

    protected ApplicationSetting() { }
    public static ApplicationSetting of(String key, Map<String, Object> value) {
        ApplicationSetting setting = new ApplicationSetting(); setting.key = key;
        setting.value = value == null ? new HashMap<>() : new HashMap<>(value); setting.updatedAt = Instant.now();
        return setting;
    }
    public void update(Map<String, Object> value) { this.value = new HashMap<>(value); this.updatedAt = Instant.now(); }
    @PrePersist @PreUpdate void touch() { if (updatedAt == null) updatedAt = Instant.now(); }
    public String getKey() { return key; }
    public Map<String, Object> getValue() { return value; }
    public Instant getUpdatedAt() { return updatedAt; }
}
