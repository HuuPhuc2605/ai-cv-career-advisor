package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import lombok.*;

import java.time.Instant;

@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowEntity {


    private String taskId;

    // API/events use taskId; the Supabase workflows table uses id.
    @com.fasterxml.jackson.annotation.JsonProperty("id")
    public String getTaskId() { return taskId; }

    @com.fasterxml.jackson.annotation.JsonProperty("id")
    public void setTaskId(String value) { taskId = value; }

    private String userId;

    private String cvId;


    @Builder.Default
    private WorkflowState currentState = WorkflowState.PENDING;


    @Builder.Default
    private WorkflowStatus status = WorkflowStatus.QUEUED;

    @Builder.Default
    private int retryCount = 0;


    private ErrorCode lastErrorCode;


    private Instant startedAt;

    private Instant completedAt;


    private Instant updatedAt;

    private Instant deletedAt;

    public int getProgress() {
        if (currentState == null) {
            return 0;
        }
        return switch (currentState) {
            case PENDING -> 0;
            case PARSING -> 20;
            case MATCHING -> 60;
            case ANALYZING_GAP -> 80;
            case COMPLETED -> 100;
            case RETRYING -> 20;
            case FAILED, CANCELLED -> 0;
        };
    }
}
