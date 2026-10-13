package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import lombok.*;

import java.time.Instant;

@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowRetryEntity {


    private Long id;

    private String taskId;

    private int attemptNumber;

    private String failedStep;


    private ErrorCode errorCode;

    private Instant nextRetryAt;


    private Instant createdAt;
}
