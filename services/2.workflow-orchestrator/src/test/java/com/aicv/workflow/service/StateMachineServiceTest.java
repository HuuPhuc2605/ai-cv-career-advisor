package com.aicv.workflow.service;

import com.aicv.workflow.config.StateMachineConfig;
import com.aicv.workflow.entity.*;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.statemachine.config.StateMachineFactory;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class StateMachineServiceTest {
    @Test
    void permanentQuotaFailureIsSubmittedInOneRpcWithoutSchedulingRetry() {
        var state = mock(WorkflowStateService.class);
        var entity = WorkflowEntity.builder().taskId("quota_task").currentState(WorkflowState.PARSING).build();
        when(state.getWorkflow("quota_task")).thenReturn(entity);
        when(state.transitionWithHistory(any(), any(), any())).thenAnswer(call -> {
            List<java.util.Map<String, Object>> entries = call.getArgument(2);
            assertEquals(2, entries.size());
            assertEquals("PARSE_FAILED", entries.get(0).get("event"));
            assertEquals("FAIL", entries.get(1).get("event"));
            return call.getArgument(0);
        });
        var service = new StateMachineService(null, state);
        var result = service.applyPermanentParseFailure("quota_task", com.aicv.workflow.common.ErrorCode.PARSER_ERROR);
        assertEquals(WorkflowState.FAILED, result.getCurrentState());
        assertEquals(com.aicv.workflow.common.ErrorCode.PARSER_ERROR, result.getLastErrorCode());
        verify(state, times(1)).transitionWithHistory(any(), eq(WorkflowState.PARSING), any());
    }
    @Test
    void adminCanRestartFailedWorkflow() {
        try (var context = new AnnotationConfigApplicationContext(StateMachineConfig.class)) {
            var state = mock(WorkflowStateService.class);
            var entity = WorkflowEntity.builder().taskId("failed_task").currentState(WorkflowState.FAILED).build();
            when(state.getWorkflow("failed_task")).thenReturn(entity);
            when(state.transitionWithHistory(any(), any(), any())).thenAnswer(call -> call.getArgument(0));
            var service = new StateMachineService(context.getBean(StateMachineFactory.class), state);
            assertEquals(WorkflowState.PARSING, service.applyTransition("failed_task", WorkflowEvent.FORCE_RETRY, "ADMIN", null).getCurrentState());
            verify(state).transitionWithHistory(any(), eq(WorkflowState.FAILED), any());
        }
    }
    @Test
    void matchingAndGapAreSubmittedInOneRpcWithTwoHistoryEntries() {
        try (var context = new AnnotationConfigApplicationContext(StateMachineConfig.class)) {
            WorkflowStateService state = mock(WorkflowStateService.class);
            WorkflowEntity entity = WorkflowEntity.builder().taskId("task_test")
                    .currentState(WorkflowState.MATCHING).build();
            when(state.getWorkflow("task_test")).thenReturn(entity);
            when(state.transitionWithHistory(any(), any(), any())).thenAnswer(call -> {
                List<java.util.Map<String, Object>> history = call.getArgument(2);
                assertEquals(2, history.size());
                assertEquals("MATCH_SUCCESS", history.get(0).get("event"));
                assertEquals("GAP_SUCCESS", history.get(1).get("event"));
                return call.getArgument(0);
            });
            var service = new StateMachineService(context.getBean(StateMachineFactory.class), state);
            assertEquals(WorkflowState.COMPLETED,
                    service.applyMatchingAndGapCompletion("task_test", "MATCHER").getCurrentState());
            verify(state, times(1)).transitionWithHistory(any(), eq(WorkflowState.MATCHING), any());
            verify(state, never()).saveWorkflow(any());
            verify(state, never()).recordHistory(any(), any(), any(), any(), any(), any());
        }
    }
}
