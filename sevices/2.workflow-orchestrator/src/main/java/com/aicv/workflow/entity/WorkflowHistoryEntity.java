package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import lombok.*;

import java.time.Instant;

@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowHistoryEntity {


    private Long id;

    private String taskId;


    private WorkflowState fromState;


    private WorkflowState toState;

    private String event;

    private String triggeredBy;


    private ErrorCode errorCode;


    private Instant createdAt;
}
