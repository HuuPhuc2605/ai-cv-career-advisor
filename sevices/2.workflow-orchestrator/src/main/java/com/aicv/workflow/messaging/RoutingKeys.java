package com.aicv.workflow.messaging;

public final class RoutingKeys {

    private RoutingKeys() {}

    public static final String RK_CV_PARSE_REQUESTED = "cv.parse.requested";
    public static final String RK_CV_PARSED = "cv.parsed";
    public static final String RK_CV_PARSE_FAILED = "cv.parse.failed";

    public static final String RK_MATCHING_REQUESTED = "matching.requested";
    public static final String RK_MATCHING_COMPLETED = "matching.completed";
    public static final String RK_MATCHING_FAILED = "matching.failed";

    public static final String RK_WORKFLOW_COMPLETED = "workflow.completed";
    public static final String RK_WORKFLOW_FAILED = "workflow.failed";

    public static final String RK_ACCOUNT_DELETION_REQUESTED = "account.deletion.requested";
    public static final String RK_ACCOUNT_DELETION_ACK = "account.deletion.acknowledged";

    public static final String RK_WORKFLOW_DLQ_ALERT = "workflow.dlq.alert";
    public static final String RK_DLQ_WORKFLOW = "dlq.workflow";
}
