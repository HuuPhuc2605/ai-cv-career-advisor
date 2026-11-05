package com.aicv.workflow.service;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.common.PageResponse;
import com.aicv.workflow.dto.*;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.repository.NotificationRepository;
import com.aicv.workflow.security.UserPrincipal;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class WorkflowApiService {

    private final WorkflowStateService stateService;
    private final StateMachineService stateMachineService;
    private final TaskDispatcherService taskDispatcherService;
    private final RetryHandlerService retryHandlerService;
    private final NotificationRepository notificationRepository;
    private final com.aicv.workflow.repository.CvRepository cvRepository;

    public WorkflowResponse createWorkflow(CreateWorkflowRequest request, UserPrincipal principal) {
        String userId = principal.getUserId();
        cvRepository.owned(request.getCvId(), userId);
        String taskId = "task_" + (request.getRequestId() == null ? UUID.randomUUID()
                : UUID.nameUUIDFromBytes((userId + ":" + request.getRequestId())
                        .getBytes(java.nio.charset.StandardCharsets.UTF_8)))
                .toString().replace("-", "");

        log.info("Creating workflow: taskId={}, cvId={}", taskId, request.getCvId());

        WorkflowEntity workflow;
        try {
            workflow = stateService.getWorkflow(taskId);
        } catch (AppException error) {
            if (error.getStatus() != org.springframework.http.HttpStatus.NOT_FOUND)
                throw error;
            try {
                workflow = stateService.createWorkflow(taskId, userId, request.getCvId());
            } catch (AppException creationError) {
                // A concurrent identical request may have committed the same ID.
                try {
                    workflow = stateService.getWorkflow(taskId);
                } catch (AppException lookupError) {
                    throw creationError;
                }
            }
        }
        checkOwnership(workflow, principal);
        if (!request.getCvId().equals(workflow.getCvId())) {
            throw AppException.conflict(ErrorCode.INVALID_PAYLOAD, "requestId is already used for another CV");
        }
        if (workflow.getCurrentState() != WorkflowState.PENDING)
            return WorkflowResponse.fromEntity(workflow);

        // Transition from PENDING to PARSING and dispatch parse task
        try {
            stateMachineService.applyTransition(taskId, WorkflowEvent.START, "API_START", null);
        } catch (AppException transitionError) {
            workflow = stateService.getWorkflow(taskId);
            if (workflow.getCurrentState() == WorkflowState.PENDING)
                throw transitionError;
            return WorkflowResponse.fromEntity(workflow);
        }
        taskDispatcherService.dispatchParseTask(taskId, request.getCvId(), request.getTargetCareerId());

        workflow = stateService.getWorkflow(taskId);
        return WorkflowResponse.fromEntity(workflow);
    }

    public WorkflowResponse getWorkflowStatus(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        checkOwnership(workflow, principal);
        return WorkflowResponse.fromEntity(workflow);
    }

    public PageResponse<WorkflowResponse> listUserWorkflows(UserPrincipal principal, Pageable pageable) {
        Page<WorkflowEntity> page = stateService.listUserWorkflows(principal.getUserId(), pageable);
        return PageResponse.from(page.map(WorkflowResponse::fromEntity));
    }

    public List<WorkflowHistoryResponse> getWorkflowHistory(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        checkOwnership(workflow, principal);

        List<WorkflowHistoryEntity> histories = stateService.getHistories(taskId);
        return histories.stream().map(WorkflowHistoryResponse::fromEntity).toList();
    }

    public List<WorkflowRetryResponse> getWorkflowRetries(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        checkOwnership(workflow, principal);

        List<WorkflowRetryEntity> retries = stateService.getRetries(taskId);
        return retries.stream().map(WorkflowRetryResponse::fromEntity).toList();
    }

    public WorkflowResponse retryWorkflow(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        checkOwnership(workflow, principal);

        if (workflow.getCurrentState() != WorkflowState.RETRYING) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Immediate retry is allowed only when workflow is in RETRYING state. Current: "
                            + workflow.getCurrentState());
        }

        retryHandlerService.executeImmediateRetry(taskId);
        workflow = stateService.getWorkflow(taskId);
        return WorkflowResponse.fromEntity(workflow);
    }

    public WorkflowResponse cancelWorkflow(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        checkOwnership(workflow, principal);

        if (workflow.getCurrentState() == WorkflowState.COMPLETED
                || workflow.getCurrentState() == WorkflowState.FAILED
                || workflow.getCurrentState() == WorkflowState.CANCELLED) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Cannot cancel terminal workflow in state: " + workflow.getCurrentState());
        }

        workflow = stateMachineService.applyTransition(taskId, WorkflowEvent.CANCEL, principal.getUserId(),
                ErrorCode.OPERATION_CANCELLED);
        return WorkflowResponse.fromEntity(workflow);
    }

    // Admin operations

    public PageResponse<WorkflowResponse> adminListWorkflows(WorkflowStatus status, Pageable pageable) {
        Page<WorkflowEntity> page = stateService.listAdminWorkflows(status, pageable);
        return PageResponse.from(page.map(WorkflowResponse::fromEntity));
    }

    public WorkflowResponse adminForceRetry(String taskId, UserPrincipal principal) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);

        if (workflow.getCurrentState() != WorkflowState.FAILED) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Force-retry is allowed only from FAILED state. Current state: " + workflow.getCurrentState());
        }

        log.info("Admin force-retry initiated by {} for taskId={}", principal.getUserId(), taskId);

        // Apply FORCE_RETRY transition: FAILED -> PARSING
        workflow = stateMachineService.applyTransition(taskId, WorkflowEvent.FORCE_RETRY,
                "ADMIN:" + principal.getUserId(), null);
        taskDispatcherService.dispatchParseTask(taskId, workflow.getCvId(), null);

        return WorkflowResponse.fromEntity(workflow);
    }

    public AdminWorkflowStatsResponse adminGetStats() {
        Map<String, Long> statusCounts = new HashMap<>();
        for (WorkflowStatus status : WorkflowStatus.values()) {
            statusCounts.put(status.name(), stateService.countByStatus(status));
        }

        long dlqAlertCount = notificationRepository.countByType(NotificationType.SYSTEM_ALERT);

        return AdminWorkflowStatsResponse.builder()
                .statusCounts(statusCounts)
                .dlqAlertCount(dlqAlertCount)
                .build();
    }

    private void checkOwnership(WorkflowEntity workflow, UserPrincipal principal) {
        if (principal.isAdmin()) {
            return;
        }
        if (!workflow.getUserId().equals(principal.getUserId())) {
            throw AppException.forbidden(ErrorCode.FORBIDDEN, "You do not own this workflow");
        }
    }
}
