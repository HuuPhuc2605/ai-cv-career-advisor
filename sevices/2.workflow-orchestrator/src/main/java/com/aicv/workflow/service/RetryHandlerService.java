package com.aicv.workflow.service;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Service;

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

        // Retry count/history/nextRetryAt are written in the transition transaction by migration003.
        boolean exhausted = workflow.getRetryCount() >= maxAttempts;
        boolean budget = Duration.between(workflow.getStartedAt(), Instant.now()).toMinutes() >= maxBudgetMinutes;
        var retries = stateService.getRetries(taskId);
        var last = retries.isEmpty() ? null : retries.get(retries.size()-1);
        if(last==null) throw new AppException(org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE,
                ErrorCode.SYSTEM_ERROR,"Retry metadata unavailable; check runtime migration");
        if (budget || (exhausted && last != null && last.getNextRetryAt() == null)) {
            stateMachineService.applyTransition(taskId, WorkflowEvent.FAIL, "RETRY_EXHAUSTED", ErrorCode.RETRY_EXHAUSTED);
            return;
        }
        Instant due = last == null || last.getNextRetryAt() == null ? Instant.now() : last.getNextRetryAt();
        taskScheduler.schedule(() -> executeScheduledRetry(taskId), due);
    }

    public long calculateDelayMs(int attempt) {
        return Math.min(1000L * (1L << (attempt - 1)), 4000L);
    }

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

    public void executeRetryTransitionAndDispatch(WorkflowEntity workflow) {
        String taskId = workflow.getTaskId();
        var retries = stateService.getRetries(taskId);
        if(retries.isEmpty()) throw new AppException(org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE,
                ErrorCode.SYSTEM_ERROR,"Retry metadata unavailable; check runtime migration");
        boolean expired = Duration.between(workflow.getStartedAt(), Instant.now()).toMinutes() >= maxBudgetMinutes;
        boolean exhausted = !retries.isEmpty() && retries.get(retries.size() - 1).getNextRetryAt() == null;
        if (expired || exhausted) {
            stateMachineService.applyTransition(taskId, WorkflowEvent.FAIL, "RETRY_EXHAUSTED", ErrorCode.RETRY_EXHAUSTED);
            return;
        }
        log.info("Executing retry transition for taskId={}", taskId);
        stateMachineService.applyTransition(taskId, WorkflowEvent.RETRY, "RETRY_SCHEDULER", null);
        taskDispatcherService.dispatchParseTask(taskId, workflow.getCvId(), null);
    }
}
