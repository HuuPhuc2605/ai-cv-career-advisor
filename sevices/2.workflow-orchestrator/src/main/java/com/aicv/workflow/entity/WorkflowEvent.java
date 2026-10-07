package com.aicv.workflow.entity;

public enum WorkflowEvent {
    START,
    PARSE_SUCCESS,
    PARSE_FAILED,
    MATCH_SUCCESS,
    MATCH_FAILED,
    GAP_SUCCESS,
    GAP_FAILED,
    RETRY,
    FAIL,
    CANCEL,
    FORCE_RETRY
}
