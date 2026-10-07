package com.aicv.workflow.service;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.Instant;

@Slf4j
@Service
@RequiredArgsConstructor
public class RetryHandlerService {

    private final WorkflowStateService stateService;
    private final StateMachineService stateMachineService;
    private final TaskDispatcherService taskDispatcherService;
    private final NotificationService notificationService;
    private final ThreadPoolTaskScheduler taskScheduler;

    @Value("${app.workflow.retry.max-attempts:3}")
    private int maxAttempts;

    @Value("${app.workflow.retry.max-budget-minutes:5}")
    private int maxBudgetMinutes;

    @Transactional
    public void handleFailure(String taskId, String failedStep, ErrorCode errorCode) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);

        // Step 1: Transition to RETRYING if not already
        if (workflow.getCurrentState() != WorkflowState.RETRYING) {
            WorkflowEvent failEvent = switch (workflow.getCurrentState()) {
                case PARSING -> WorkflowEvent.PARSE_FAILED;
                case MATCHING -> WorkflowEvent.MATCH_FAILED;
                case ANALYZING_GAP -> WorkflowEvent.GAP_FAILED;
                default -> WorkflowEvent.PARSE_FAILED;
            };
            workflow = stateMachineService.applyTransition(taskId, failEvent, failedStep, errorCode);
        }

        int currentRetries = workflow.getRetryCount();
        int nextAttempt = currentRetries + 1;
        Instant startedAt = workflow.getStartedAt();
        Duration elapsed = Duration.between(startedAt, Instant.now());

        boolean budgetExhausted = elapsed.toMinutes() >= maxBudgetMinutes;
        boolean attemptsExhausted = nextAttempt > maxAttempts;

        if (attemptsExhausted || budgetExhausted) {
            log.warn("Retry exhausted for taskId={}: attempt={}/{}, elapsedMinutes={}/{}",
                    taskId, nextAttempt, maxAttempts, elapsed.toMinutes(), maxBudgetMinutes);

            // Fail the workflow
            stateMachineService.applyTransition(taskId, WorkflowEvent.FAIL, "RETRY_EXHAUSTED", ErrorCode.RETRY_EXHAUSTED);
            stateService.recordRetry(taskId, nextAttempt, failedStep, ErrorCode.RETRY_EXHAUSTED, null);

            // Notify & dispatch
            notificationService.createNotification(
                    workflow.getUserId(),
                    taskId,
                    NotificationType.WORKFLOW_FAILED,
                    "Phân tích CV không thành công",
                    "Hệ thống đã thử lại tối đa nhưng không thành công. Mã lỗi: " + errorCode
            );
            taskDispatcherService.dispatchWorkflowFailed(taskId, workflow.getUserId(), ErrorCode.RETRY_EXHAUSTED);
            return;
        }

        // Calculate backoff: 1s, 2s, 4s
        long delayMs = calculateDelayMs(nextAttempt);
        Instant nextRetryAt = Instant.now().plusMillis(delayMs);

        workflow.setRetryCount(nextAttempt);
        workflow.setLastErrorCode(errorCode);
        stateService.saveWorkflow(workflow);
        stateService.recordRetry(taskId, nextAttempt, failedStep, errorCode, nextRetryAt);

        log.info("Scheduled retry for taskId={}: attempt={}, delayMs={}, nextRetryAt={}",
                taskId, nextAttempt, delayMs, nextRetryAt);

        taskScheduler.schedule(() -> executeScheduledRetry(taskId), nextRetryAt);
    }

    public long calculateDelayMs(int attempt) {
        return Math.min(1000L * (1L << (attempt - 1)), 4000L);
    }

    @Transactional
    public void executeImmediateRetry(String taskId) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        if (workflow.getCurrentState() != WorkflowState.RETRYING) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Retry is only allowed when state is RETRYING, current state=" + workflow.getCurrentState());
        }
        executeRetryTransitionAndDispatch(workflow);
    }

    public void executeScheduledRetry(String taskId) {
        try {
            WorkflowEntity workflow = stateService.getWorkflow(taskId);
            if (workflow.getCurrentState() == WorkflowState.RETRYING) {
                executeRetryTransitionAndDispatch(workflow);
            } else {
                log.info("Workflow taskId={} is no longer RETRYING (current={}), skipping scheduled retry",
                        taskId, workflow.getCurrentState());
            }
        } catch (Exception e) {
            log.error("Failed to execute scheduled retry for taskId={}", taskId, e);
        }
    }

    @Transactional
    public void executeRetryTransitionAndDispatch(WorkflowEntity workflow) {
        String taskId = workflow.getTaskId();
        log.info("Executing retry transition for taskId={}", taskId);
        stateMachineService.applyTransition(taskId, WorkflowEvent.RETRY, "RETRY_SCHEDULER", null);
        taskDispatcherService.dispatchParseTask(taskId, workflow.getCvId(), null);
    }
}
