package com.aicv.workflow.entity;

public enum WorkflowState {
    PENDING,
    PARSING,
    MATCHING,
    ANALYZING_GAP,
    COMPLETED,
    FAILED,
    RETRYING,
    CANCELLED
}
