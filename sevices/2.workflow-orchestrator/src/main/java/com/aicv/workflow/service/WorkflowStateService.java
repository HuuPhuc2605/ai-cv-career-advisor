package com.aicv.workflow.service;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.repository.WorkflowHistoryRepository;
import com.aicv.workflow.repository.WorkflowRepository;
import com.aicv.workflow.repository.WorkflowRetryRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Collection;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class WorkflowStateService {

    private final WorkflowRepository workflowRepository;
    private final WorkflowHistoryRepository historyRepository;
    private final WorkflowRetryRepository retryRepository;

    public WorkflowEntity createWorkflow(String taskId, String userId, String cvId) {
        WorkflowEntity entity = WorkflowEntity.builder()
                .taskId(taskId)
                .userId(userId)
                .cvId(cvId)
                .currentState(WorkflowState.PENDING)
                .status(WorkflowStatus.QUEUED)
                .retryCount(0)
                .startedAt(Instant.now())
                .build();

        WorkflowEntity saved = workflowRepository.createWithHistory(entity);
        return saved;
    }

    public WorkflowEntity getWorkflow(String taskId) {
        return workflowRepository.findByTaskIdAndDeletedAtIsNull(taskId)
                .orElseThrow(() -> AppException.notFound(ErrorCode.WORKFLOW_NOT_FOUND, "Workflow not found with taskId=" + taskId));
    }

    public WorkflowEntity transitionWithHistory(WorkflowEntity entity, WorkflowState expected,
                                                java.util.List<java.util.Map<String, Object>> history) {
        return workflowRepository.transition(entity, expected, history);
    }

    public WorkflowEntity saveWorkflow(WorkflowEntity entity) {
        return workflowRepository.save(entity);
    }

    public WorkflowHistoryEntity recordHistory(String taskId, WorkflowState fromState, WorkflowState toState,
                                               String event, String triggeredBy, ErrorCode errorCode) {
        WorkflowHistoryEntity history = WorkflowHistoryEntity.builder()
                .taskId(taskId)
                .fromState(fromState)
                .toState(toState)
                .event(event)
                .triggeredBy(triggeredBy)
                .errorCode(errorCode)
                .createdAt(Instant.now())
                .build();
        return historyRepository.save(history);
    }

    public WorkflowRetryEntity recordRetry(String taskId, int attemptNumber, String failedStep,
                                           ErrorCode errorCode, Instant nextRetryAt) {
        WorkflowRetryEntity retry = WorkflowRetryEntity.builder()
                .taskId(taskId)
                .attemptNumber(attemptNumber)
                .failedStep(failedStep)
                .errorCode(errorCode)
                .nextRetryAt(nextRetryAt)
                .createdAt(Instant.now())
                .build();
        return retryRepository.save(retry);
    }

    public List<WorkflowHistoryEntity> getHistories(String taskId) {
        return historyRepository.findByTaskIdOrderByCreatedAtAsc(taskId);
    }

    public List<WorkflowRetryEntity> getRetries(String taskId) {
        return retryRepository.findByTaskIdOrderByAttemptNumberAsc(taskId);
    }

    public Page<WorkflowEntity> listUserWorkflows(String userId, Pageable pageable) {
        return workflowRepository.findByUserIdAndDeletedAtIsNull(userId, pageable);
    }

    public Page<WorkflowEntity> listAdminWorkflows(WorkflowStatus status, Pageable pageable) {
        if (status != null) {
            return workflowRepository.findByStatusAndDeletedAtIsNull(status, pageable);
        }
        return workflowRepository.findByDeletedAtIsNull(pageable);
    }

    public List<WorkflowEntity> findActiveWorkflows(Collection<WorkflowState> states) {
        return workflowRepository.findByCurrentStateInAndDeletedAtIsNull(states);
    }

    public long countByStatus(WorkflowStatus status) {
        return workflowRepository.countByStatusAndDeletedAtIsNull(status);
    }

    public void anonymizeAndSoftDeleteUserWorkflows(String userId, String pseudonym) {
        List<WorkflowEntity> workflows = workflowRepository.findByUserIdAndDeletedAtIsNull(userId);
        Instant now = Instant.now();
        for (WorkflowEntity wf : workflows) {
            wf.setUserId(pseudonym);
            wf.setDeletedAt(now);
            workflowRepository.save(wf);
        }
        log.info("Anonymized and soft-deleted {} workflows for userId={}", workflows.size(), userId);
    }
}
