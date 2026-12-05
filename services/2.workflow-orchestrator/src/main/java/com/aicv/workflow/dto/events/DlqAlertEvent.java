package com.aicv.workflow.dto.events;

import com.aicv.workflow.common.ErrorCode;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class DlqAlertEvent {

    private String taskId;
    private String queue;
    private ErrorCode errorCode;
    private String alertLevel;
    private long countInWindow;
    private Instant occurredAt;
}
