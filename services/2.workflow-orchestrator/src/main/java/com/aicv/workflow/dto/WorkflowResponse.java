package com.aicv.workflow.dto;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.WorkflowEntity;
import com.aicv.workflow.entity.WorkflowState;
import com.aicv.workflow.entity.WorkflowStatus;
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
public class WorkflowResponse {

    private String taskId;
    private String cvId;
    private WorkflowStatus status;
    private WorkflowState currentState;
    private int progress;
    private int retryCount;
    private ErrorCode lastErrorCode;
    private Instant startedAt;
    private Instant completedAt;
    private Instant updatedAt;

    public static WorkflowResponse fromEntity(WorkflowEntity entity) {
        if (entity == null) {
            return null;
        }
        return WorkflowResponse.builder()
                .taskId(entity.getTaskId())
                .cvId(entity.getCvId())
                .status(entity.getStatus())
                .currentState(entity.getCurrentState())
                .progress(entity.getProgress())
                .retryCount(entity.getRetryCount())
                .lastErrorCode(entity.getLastErrorCode())
                .startedAt(entity.getStartedAt())
                .completedAt(entity.getCompletedAt())
                .updatedAt(entity.getUpdatedAt())
                .build();
    }
}
