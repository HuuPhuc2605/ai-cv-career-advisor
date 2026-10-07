package com.aicv.workflow.service;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.WorkflowEntity;
import com.aicv.workflow.entity.WorkflowEvent;
import com.aicv.workflow.entity.WorkflowState;
import com.aicv.workflow.entity.WorkflowStatus;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.statemachine.StateMachine;
import org.springframework.statemachine.config.StateMachineFactory;
import org.springframework.statemachine.support.DefaultStateMachineContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;

@Slf4j
@Service
@RequiredArgsConstructor
public class StateMachineService {

    private final StateMachineFactory<WorkflowState, WorkflowEvent> stateMachineFactory;
    private final WorkflowStateService stateService;

    /**
     * Applies a single state transition to a workflow within a database transaction.
     */
    @Transactional
    public WorkflowEntity applyTransition(String taskId, WorkflowEvent event, String triggeredBy, ErrorCode errorCode) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        WorkflowState currentState = workflow.getCurrentState();

        StateMachine<WorkflowState, WorkflowEvent> sm = buildStateMachine(taskId, currentState);

        boolean accepted = sm.sendEvent(event);
        if (!accepted) {
            log.warn("Invalid state transition rejected: taskId={}, currentState={}, event={}",
                    taskId, currentState, event);
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Invalid transition from " + currentState + " on event " + event);
        }

        WorkflowState newState = sm.getState().getId();
        log.info("Transition applied: taskId={}, from={}, to={}, event={}, triggeredBy={}",
                taskId, currentState, newState, event, triggeredBy);

        workflow.setCurrentState(newState);
        workflow.setStatus(WorkflowStatus.fromState(newState));
        if (errorCode != null) {
            workflow.setLastErrorCode(errorCode);
        }
        if (newState == WorkflowState.COMPLETED || newState == WorkflowState.FAILED || newState == WorkflowState.CANCELLED) {
            workflow.setCompletedAt(Instant.now());
        }

        WorkflowEntity updated = stateService.saveWorkflow(workflow);
        stateService.recordHistory(taskId, currentState, newState, event.name(), triggeredBy, errorCode);

        return updated;
    }

    /**
     * Requirement from design:
     * On matching.completed, Service 2 validates current state and, in ONE database transaction,
     * applies MATCH_SUCCESS (enters ANALYZING_GAP) then GAP_SUCCESS (enters COMPLETED).
     * The commit writes two history records.
     */
    @Transactional
    public WorkflowEntity applyMatchingAndGapCompletion(String taskId, String triggeredBy) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        WorkflowState initialState = workflow.getCurrentState();

        if (initialState != WorkflowState.MATCHING) {
            log.warn("Cannot complete matching and gap for taskId={} in state={}", taskId, initialState);
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Workflow is in " + initialState + ", expected MATCHING");
        }

        // Step 1: MATCHING --MATCH_SUCCESS--> ANALYZING_GAP
        StateMachine<WorkflowState, WorkflowEvent> sm1 = buildStateMachine(taskId, initialState);
        boolean accepted1 = sm1.sendEvent(WorkflowEvent.MATCH_SUCCESS);
        if (!accepted1) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Failed to transition from MATCHING on MATCH_SUCCESS");
        }
        WorkflowState midState = sm1.getState().getId();
        stateService.recordHistory(taskId, initialState, midState, WorkflowEvent.MATCH_SUCCESS.name(), triggeredBy, null);

        // Step 2: ANALYZING_GAP --GAP_SUCCESS--> COMPLETED
        StateMachine<WorkflowState, WorkflowEvent> sm2 = buildStateMachine(taskId, midState);
        boolean accepted2 = sm2.sendEvent(WorkflowEvent.GAP_SUCCESS);
        if (!accepted2) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Failed to transition from ANALYZING_GAP on GAP_SUCCESS");
        }
        WorkflowState finalState = sm2.getState().getId();
        stateService.recordHistory(taskId, midState, finalState, WorkflowEvent.GAP_SUCCESS.name(), triggeredBy, null);

        // Update workflow entity to COMPLETED
        workflow.setCurrentState(finalState);
        workflow.setStatus(WorkflowStatus.DONE);
        workflow.setCompletedAt(Instant.now());
        workflow.setLastErrorCode(null);

        WorkflowEntity completed = stateService.saveWorkflow(workflow);
        log.info("Matching and gap analysis completed atomically: taskId={}, finalState={}", taskId, finalState);

        return completed;
    }

    /**
     * Builds and restores a StateMachine instance with the given current state.
     */
    private StateMachine<WorkflowState, WorkflowEvent> buildStateMachine(String taskId, WorkflowState state) {
        StateMachine<WorkflowState, WorkflowEvent> sm = stateMachineFactory.getStateMachine(taskId);
        sm.stopReactively().block();

        sm.getStateMachineAccessor()
                .doWithAllRegions(accessor -> accessor.resetStateMachineReactively(
                        new DefaultStateMachineContext<>(state, null, null, null)
                ).block());

        sm.startReactively().block();
        return sm;
    }
}
