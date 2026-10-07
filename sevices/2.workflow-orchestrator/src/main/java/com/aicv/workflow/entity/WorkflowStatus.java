package com.aicv.workflow.entity;

public enum WorkflowStatus {
    QUEUED,
    PROCESSING,
    DONE,
    FAILED,
    CANCELLED;

    public static WorkflowStatus fromState(WorkflowState state) {
        if (state == null) {
            return QUEUED;
        }
        return switch (state) {
            case PENDING -> QUEUED;
            case PARSING, MATCHING, ANALYZING_GAP, RETRYING -> PROCESSING;
            case COMPLETED -> DONE;
            case FAILED -> FAILED;
            case CANCELLED -> CANCELLED;
        };
    }
}
