package com.aicv.workflow.dto.events;

import com.aicv.workflow.common.ErrorCode;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.EqualsAndHashCode;
import lombok.NoArgsConstructor;
import lombok.experimental.SuperBuilder;

import java.time.Instant;

@Data
@SuperBuilder
@NoArgsConstructor
@AllArgsConstructor
@EqualsAndHashCode(callSuper = true)
public class WorkflowFailedEvent extends BaseEvent {

    private String userId;
    private ErrorCode errorCode;
    private Instant failedAt;
}
