package com.aicv.workflow.service;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.dto.events.*;
import com.aicv.workflow.messaging.MessageProducer;
import com.aicv.workflow.messaging.RoutingKeys;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class TaskDispatcherService {

    private final MessageProducer messageProducer;
    private final com.aicv.workflow.repository.CvRepository cvRepository;
    private final WorkflowStateService stateService;

    private void executeAfterCommitOrNow(Runnable task) {
        task.run();
    }

    // State transitions enqueue these commands atomically in workflow_outbox (migration 003).
    public void dispatchParseTask(String taskId, String cvId, String targetCareerId) { }
    public void dispatchMatchingTask(String taskId, String cvId, Object extractedData) { }
    public void dispatchWorkflowCompleted(String taskId, String userId) { }
    public void dispatchWorkflowFailed(String taskId, String userId, ErrorCode errorCode) { }

    public void dispatchAccountDeletionAck(String deletionRequestId, boolean success, ErrorCode errorCode) {
        executeAfterCommitOrNow(() -> {
            AccountDeletionAckEvent ack = AccountDeletionAckEvent.builder()
                    .deletionRequestId(deletionRequestId)
                    .service("workflow-orchestrator")
                    .success(success)
                    .errorCode(errorCode)
                    .completedAt(Instant.now())
                    .build();

            log.info("Dispatching account.deletion.acknowledged for deletionRequestId={}", deletionRequestId);
            messageProducer.send(RoutingKeys.RK_ACCOUNT_DELETION_ACK, ack, deletionRequestId);
        });
    }

    public void dispatchDlqAlert(DlqAlertEvent alertEvent) {
        executeAfterCommitOrNow(() -> {
            log.warn("Dispatching workflow.dlq.alert for taskId={}, countInWindow={}",
                    alertEvent.getTaskId(), alertEvent.getCountInWindow());
            messageProducer.send(RoutingKeys.RK_WORKFLOW_DLQ_ALERT, alertEvent, alertEvent.getTaskId());
        });
    }
}
