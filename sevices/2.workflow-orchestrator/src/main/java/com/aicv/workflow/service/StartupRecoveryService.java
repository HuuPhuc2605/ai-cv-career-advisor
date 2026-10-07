package com.aicv.workflow.service;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.WorkflowEntity;
import com.aicv.workflow.entity.WorkflowEvent;
import com.aicv.workflow.entity.WorkflowRetryEntity;
import com.aicv.workflow.entity.WorkflowState;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.util.EnumSet;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class StartupRecoveryService {

    private final WorkflowStateService stateService;
    private final StateMachineService stateMachineService;
    private final TaskDispatcherService taskDispatcherService;
    private final RetryHandlerService retryHandlerService;
    private final ThreadPoolTaskScheduler taskScheduler;

    @EventListener(ApplicationReadyEvent.class)
    public void onApplicationReady() {
        log.info("Starting workflow recovery scan for active workflows...");
        List<WorkflowEntity> activeWorkflows = stateService.findActiveWorkflows(
                EnumSet.of(WorkflowState.PENDING, WorkflowState.PARSING, WorkflowState.MATCHING,
                        WorkflowState.ANALYZING_GAP, WorkflowState.RETRYING)
        );

        log.info("Found {} active workflows to examine for recovery", activeWorkflows.size());

        for (WorkflowEntity wf : activeWorkflows) {
            try {
                recoverWorkflow(wf);
            } catch (Exception e) {
                log.error("Failed to recover workflow taskId={}", wf.getTaskId(), e);
            }
        }
    }

    private void recoverWorkflow(WorkflowEntity wf) {
        String taskId = wf.getTaskId();
        WorkflowState state = wf.getCurrentState();
        Instant now = Instant.now();

        log.info("Recovering workflow taskId={}, state={}", taskId, state);

        switch (state) {
            case PENDING -> {
                log.info("Dispatching initial parse task for pending workflow taskId={}", taskId);
                stateMachineService.applyTransition(taskId, WorkflowEvent.START, "RECOVERY", null);
                taskDispatcherService.dispatchParseTask(taskId, wf.getCvId(), null);
            }
            case RETRYING -> {
                List<WorkflowRetryEntity> retries = stateService.getRetries(taskId);
                Instant nextRetryAt = null;
                if (!retries.isEmpty()) {
                    WorkflowRetryEntity lastRetry = retries.get(retries.size() - 1);
                    nextRetryAt = lastRetry.getNextRetryAt();
                }

                if (nextRetryAt != null && nextRetryAt.isAfter(now)) {
                    log.info("Scheduling pending retry for taskId={} at due time {}", taskId, nextRetryAt);
                    taskScheduler.schedule(() -> retryHandlerService.executeScheduledRetry(taskId), nextRetryAt);
                } else {
                    log.info("Pending retry for taskId={} is due or past, executing immediately", taskId);
                    retryHandlerService.executeScheduledRetry(taskId);
                }
            }
            case PARSING, MATCHING, ANALYZING_GAP -> {
                Duration activeDuration = Duration.between(wf.getUpdatedAt(), now);
                // 5-minute timeout check
                if (activeDuration.toMinutes() >= 5) {
                    log.warn("Workflow taskId={} has been in {} for {}m (>5m), treating as timed out",
                            taskId, state, activeDuration.toMinutes());
                    ErrorCode timeoutCode = (state == WorkflowState.PARSING) ? ErrorCode.PARSER_TIMEOUT : ErrorCode.MATCHER_TIMEOUT;
                    retryHandlerService.handleFailure(taskId, state.name(), timeoutCode);
                } else {
                    log.info("Workflow taskId={} in state {} within timeout window ({}s elapsed), awaiting worker events",
                            taskId, state, activeDuration.toSeconds());
                }
            }
            default -> log.debug("Workflow taskId={} in state {} needs no recovery action", taskId, state);
        }
    }
}
