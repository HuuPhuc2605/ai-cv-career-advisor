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
import org.springframework.transaction.annotation.Transactional;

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

    @Transactional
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

        WorkflowEntity saved = workflowRepository.save(entity);

        recordHistory(taskId, null, WorkflowState.PENDING, "INIT", userId, null);
        return saved;
    }

    @Transactional(readOnly = true)
    public WorkflowEntity getWorkflow(String taskId) {
        return workflowRepository.findByTaskIdAndDeletedAtIsNull(taskId)
                .orElseThrow(() -> AppException.notFound(ErrorCode.WORKFLOW_NOT_FOUND, "Workflow not found with taskId=" + taskId));
    }

    @Transactional
    public WorkflowEntity saveWorkflow(WorkflowEntity entity) {
        return workflowRepository.save(entity);
    }

    @Transactional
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

    @Transactional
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

    @Transactional(readOnly = true)
    public List<WorkflowHistoryEntity> getHistories(String taskId) {
        return historyRepository.findByTaskIdOrderByCreatedAtAsc(taskId);
    }

    @Transactional(readOnly = true)
    public List<WorkflowRetryEntity> getRetries(String taskId) {
        return retryRepository.findByTaskIdOrderByAttemptNumberAsc(taskId);
    }

    @Transactional(readOnly = true)
    public Page<WorkflowEntity> listUserWorkflows(String userId, Pageable pageable) {
        return workflowRepository.findByUserIdAndDeletedAtIsNull(userId, pageable);
    }

    @Transactional(readOnly = true)
    public Page<WorkflowEntity> listAdminWorkflows(WorkflowStatus status, Pageable pageable) {
        if (status != null) {
            return workflowRepository.findByStatusAndDeletedAtIsNull(status, pageable);
        }
        return workflowRepository.findByDeletedAtIsNull(pageable);
    }

    @Transactional(readOnly = true)
    public List<WorkflowEntity> findActiveWorkflows(Collection<WorkflowState> states) {
        return workflowRepository.findByCurrentStateInAndDeletedAtIsNull(states);
    }

    @Transactional(readOnly = true)
    public long countByStatus(WorkflowStatus status) {
        return workflowRepository.countByStatusAndDeletedAtIsNull(status);
    }

    @Transactional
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
