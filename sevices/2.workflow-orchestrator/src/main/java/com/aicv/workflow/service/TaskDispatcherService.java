package com.aicv.workflow.service;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.dto.events.*;
import com.aicv.workflow.messaging.MessageProducer;
import com.aicv.workflow.messaging.RoutingKeys;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.time.Instant;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class TaskDispatcherService {

    private final MessageProducer messageProducer;

    private void executeAfterCommitOrNow(Runnable task) {
        if (TransactionSynchronizationManager.isActualTransactionActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    task.run();
                }
            });
        } else {
            task.run();
        }
    }

    public void dispatchParseTask(String taskId, String cvId, String targetCareerId) {
        executeAfterCommitOrNow(() -> {
            CvParseRequestedEvent event = CvParseRequestedEvent.builder()
                    .cvId(cvId)
                    .targetCareerId(targetCareerId)
                    .build();
            event.initDefaults(taskId);

            log.info("Dispatching cv.parse.requested for taskId={}, cvId={}", taskId, cvId);
            messageProducer.send(RoutingKeys.RK_CV_PARSE_REQUESTED, event, taskId);
        });
    }

    public void dispatchMatchingTask(String taskId, String cvId, Object extractedData) {
        executeAfterCommitOrNow(() -> {
            MatchRequestedEvent event = MatchRequestedEvent.builder()
                    .cvId(cvId)
                    .extractedData(extractedData)
                    .build();
            event.initDefaults(taskId);

            log.info("Dispatching matching.requested for taskId={}, cvId={}", taskId, cvId);
            messageProducer.send(RoutingKeys.RK_MATCHING_REQUESTED, event, taskId);
        });
    }

    public void dispatchWorkflowCompleted(String taskId, String userId) {
        executeAfterCommitOrNow(() -> {
            WorkflowCompletedEvent event = WorkflowCompletedEvent.builder()
                    .userId(userId)
                    .completedAt(Instant.now())
                    .build();
            event.initDefaults(taskId);

            log.info("Dispatching workflow.completed for taskId={}, userId={}", taskId, userId);
            messageProducer.send(RoutingKeys.RK_WORKFLOW_COMPLETED, event, taskId);
        });
    }

    public void dispatchWorkflowFailed(String taskId, String userId, ErrorCode errorCode) {
        executeAfterCommitOrNow(() -> {
            WorkflowFailedEvent event = WorkflowFailedEvent.builder()
                    .userId(userId)
                    .errorCode(errorCode)
                    .failedAt(Instant.now())
                    .build();
            event.initDefaults(taskId);

            log.info("Dispatching workflow.failed for taskId={}, userId={}, errorCode={}", taskId, userId, errorCode);
            messageProducer.send(RoutingKeys.RK_WORKFLOW_FAILED, event, taskId);
        });
    }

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
