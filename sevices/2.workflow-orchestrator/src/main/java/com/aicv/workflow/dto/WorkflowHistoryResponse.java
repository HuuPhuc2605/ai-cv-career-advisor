package com.aicv.workflow.dto;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.WorkflowHistoryEntity;
import com.aicv.workflow.entity.WorkflowState;
import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonInclude(JsonInclude.Include.NON_NULL)
public class WorkflowHistoryResponse {

    private Long id;
    private String taskId;
    private WorkflowState fromState;
    private WorkflowState toState;
    private String event;
    private String triggeredBy;
    private ErrorCode errorCode;
    private Instant createdAt;

    public static WorkflowHistoryResponse fromEntity(WorkflowHistoryEntity entity) {
        if (entity == null) {
            return null;
        }
        return WorkflowHistoryResponse.builder()
                .id(entity.getId())
                .taskId(entity.getTaskId())
                .fromState(entity.getFromState())
                .toState(entity.getToState())
                .event(entity.getEvent())
                .triggeredBy(entity.getTriggeredBy())
                .errorCode(entity.getErrorCode())
                .createdAt(entity.getCreatedAt())
                .build();
    }
}
