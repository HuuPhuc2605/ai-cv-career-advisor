package com.aicv.workflow.dto.events;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

import java.time.Instant;
import java.util.UUID;

@Data
@SuperBuilder
@NoArgsConstructor
@AllArgsConstructor
public abstract class BaseEvent {

    private String taskId;
    private String eventId;
    private Instant occurredAt;
    private String schemaVersion;

    public void initDefaults(String taskId) {
        this.taskId = taskId;
        this.eventId = UUID.randomUUID().toString();
        this.occurredAt = Instant.now();
        this.schemaVersion = "1.0";
    }
}
