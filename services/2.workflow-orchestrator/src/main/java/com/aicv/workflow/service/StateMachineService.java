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

import java.time.Instant;

@Slf4j
@Service
@RequiredArgsConstructor
public class StateMachineService {

    private final StateMachineFactory<WorkflowState, WorkflowEvent> stateMachineFactory;
    private final WorkflowStateService stateService;

    /**
     * Applies a single state transition to a workflow through an atomic Supabase RPC.
     */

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

        WorkflowEntity updated = stateService.transitionWithHistory(workflow, currentState,
                java.util.List.of(history(currentState, newState, event.name(), triggeredBy, errorCode)));

        return updated;
    }

    /**
     * Requirement from design:
     * On matching.completed, Service 2 validates current state and, in ONE Supabase RPC transaction,
     * applies MATCH_SUCCESS (enters ANALYZING_GAP) then GAP_SUCCESS (enters COMPLETED).
     * The commit writes two history records.
     */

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


        // Step 2: ANALYZING_GAP --GAP_SUCCESS--> COMPLETED
        StateMachine<WorkflowState, WorkflowEvent> sm2 = buildStateMachine(taskId, midState);
        boolean accepted2 = sm2.sendEvent(WorkflowEvent.GAP_SUCCESS);
        if (!accepted2) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION,
                    "Failed to transition from ANALYZING_GAP on GAP_SUCCESS");
        }
        WorkflowState finalState = sm2.getState().getId();


        // Update workflow entity to COMPLETED
        workflow.setCurrentState(finalState);
        workflow.setStatus(WorkflowStatus.DONE);
        workflow.setCompletedAt(Instant.now());
        workflow.setLastErrorCode(null);

        WorkflowEntity completed = stateService.transitionWithHistory(workflow, initialState, java.util.List.of(
                history(initialState, midState, "MATCH_SUCCESS", triggeredBy, null),
                history(midState, finalState, "GAP_SUCCESS", triggeredBy, null)));
        log.info("Matching and gap analysis completed atomically: taskId={}, finalState={}", taskId, finalState);

        return completed;
    }

    /**
     * Builds and restores a StateMachine instance with the given current state.
     */
    private java.util.Map<String, Object> history(WorkflowState from, WorkflowState to,
                                                   String event, String triggeredBy, ErrorCode errorCode) {
        java.util.Map<String, Object> record = new java.util.HashMap<>();
        record.put("from_state", from.name()); record.put("to_state", to.name());
        record.put("event", event); record.put("triggered_by", triggeredBy);
        record.put("error_code", errorCode == null ? null : errorCode.name());
        return record;
    }

    /** Permanent provider failures must not expose RETRYING to the scheduler. */
    public WorkflowEntity applyPermanentParseFailure(String taskId, ErrorCode errorCode) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        if (workflow.getCurrentState() != WorkflowState.PARSING) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION, "Expected PARSING");
        }
        workflow.setCurrentState(WorkflowState.FAILED);
        workflow.setStatus(WorkflowStatus.FAILED);
        workflow.setLastErrorCode(errorCode);
        workflow.setCompletedAt(Instant.now());
        return stateService.transitionWithHistory(workflow, WorkflowState.PARSING, java.util.List.of(
            history(WorkflowState.PARSING, WorkflowState.RETRYING, "PARSE_FAILED", "PARSER", errorCode),
            history(WorkflowState.RETRYING, WorkflowState.FAILED, "FAIL", "PARSER", errorCode)));
    }

    public WorkflowEntity applyPermanentMatchingFailure(String taskId, ErrorCode errorCode) {
        WorkflowEntity workflow = stateService.getWorkflow(taskId);
        if (workflow.getCurrentState() != WorkflowState.MATCHING) {
            throw AppException.badRequest(ErrorCode.INVALID_STATE_TRANSITION, "Expected MATCHING");
        }
        workflow.setCurrentState(WorkflowState.FAILED);
        workflow.setStatus(WorkflowStatus.FAILED);
        workflow.setLastErrorCode(errorCode);
        workflow.setCompletedAt(Instant.now());
        return stateService.transitionWithHistory(workflow, WorkflowState.MATCHING, java.util.List.of(
            history(WorkflowState.MATCHING, WorkflowState.RETRYING, "MATCH_FAILED", "MATCHER", errorCode),
            history(WorkflowState.RETRYING, WorkflowState.FAILED, "FAIL", "MATCHER", errorCode)));
    }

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
