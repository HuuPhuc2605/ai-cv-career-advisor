package com.aicv.workflow.dto;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.WorkflowRetryEntity;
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
public class WorkflowRetryResponse {

    private Long id;
    private String taskId;
    private int attemptNumber;
    private String failedStep;
    private ErrorCode errorCode;
    private Instant nextRetryAt;
    private Instant createdAt;

    public static WorkflowRetryResponse fromEntity(WorkflowRetryEntity entity) {
        if (entity == null) {
            return null;
        }
        return WorkflowRetryResponse.builder()
                .id(entity.getId())
                .taskId(entity.getTaskId())
                .attemptNumber(entity.getAttemptNumber())
                .failedStep(entity.getFailedStep())
                .errorCode(entity.getErrorCode())
                .nextRetryAt(entity.getNextRetryAt())
                .createdAt(entity.getCreatedAt())
                .build();
    }
}
