package com.aicv.workflow.messaging;

public final class QueueNames {

    private QueueNames() {}

    public static final String EXCHANGE_WORKFLOW = "workflow-exchange";
    public static final String EXCHANGE_DLX = "dlx.exchange";

    public static final String QUEUE_CV_PARSE_REQUESTED = "cv.parse.requested";
    public static final String QUEUE_CV_PARSED = "cv.parsed";
    public static final String QUEUE_CV_PARSE_FAILED = "cv.parse.failed";

    public static final String QUEUE_MATCHING_REQUESTED = "matching.requested";
    public static final String QUEUE_MATCHING_COMPLETED = "matching.completed";
    public static final String QUEUE_MATCHING_FAILED = "matching.failed";

    public static final String QUEUE_WORKFLOW_COMPLETED = "workflow.completed";
    public static final String QUEUE_WORKFLOW_FAILED = "workflow.failed";

    public static final String QUEUE_ACCOUNT_DELETION_REQUESTED = "account.deletion.requested";
    public static final String QUEUE_ACCOUNT_DELETION_ACKNOWLEDGED = "account.deletion.acknowledged";

    public static final String QUEUE_WORKFLOW_DLQ_ALERT = "workflow.dlq.alert";
    public static final String QUEUE_DLQ_WORKFLOW = "dlq.workflow";
}
