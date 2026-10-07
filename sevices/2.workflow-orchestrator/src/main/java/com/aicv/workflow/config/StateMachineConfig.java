package com.aicv.workflow.config;

import com.aicv.workflow.entity.WorkflowEvent;
import com.aicv.workflow.entity.WorkflowState;
import org.springframework.context.annotation.Configuration;
import org.springframework.statemachine.config.EnableStateMachineFactory;
import org.springframework.statemachine.config.EnumStateMachineConfigurerAdapter;
import org.springframework.statemachine.config.builders.StateMachineConfigurationConfigurer;
import org.springframework.statemachine.config.builders.StateMachineStateConfigurer;
import org.springframework.statemachine.config.builders.StateMachineTransitionConfigurer;

import java.util.EnumSet;

@Configuration
@EnableStateMachineFactory
public class StateMachineConfig extends EnumStateMachineConfigurerAdapter<WorkflowState, WorkflowEvent> {

    @Override
    public void configure(StateMachineConfigurationConfigurer<WorkflowState, WorkflowEvent> config) throws Exception {
        config
                .withConfiguration()
                .autoStartup(false);
    }

    @Override
    public void configure(StateMachineStateConfigurer<WorkflowState, WorkflowEvent> states) throws Exception {
        states
                .withStates()
                .initial(WorkflowState.PENDING)
                .states(EnumSet.allOf(WorkflowState.class))
                .end(WorkflowState.COMPLETED)
                .end(WorkflowState.FAILED)
                .end(WorkflowState.CANCELLED);
    }

    @Override
    public void configure(StateMachineTransitionConfigurer<WorkflowState, WorkflowEvent> transitions) throws Exception {
        transitions
                // PENDING -> PARSING
                .withExternal()
                .source(WorkflowState.PENDING).target(WorkflowState.PARSING)
                .event(WorkflowEvent.START)
                .and()

                // PARSING -> MATCHING
                .withExternal()
                .source(WorkflowState.PARSING).target(WorkflowState.MATCHING)
                .event(WorkflowEvent.PARSE_SUCCESS)
                .and()

                // PARSING -> RETRYING
                .withExternal()
                .source(WorkflowState.PARSING).target(WorkflowState.RETRYING)
                .event(WorkflowEvent.PARSE_FAILED)
                .and()

                // MATCHING -> ANALYZING_GAP
                .withExternal()
                .source(WorkflowState.MATCHING).target(WorkflowState.ANALYZING_GAP)
                .event(WorkflowEvent.MATCH_SUCCESS)
                .and()

                // MATCHING -> RETRYING
                .withExternal()
                .source(WorkflowState.MATCHING).target(WorkflowState.RETRYING)
                .event(WorkflowEvent.MATCH_FAILED)
                .and()

                // ANALYZING_GAP -> COMPLETED
                .withExternal()
                .source(WorkflowState.ANALYZING_GAP).target(WorkflowState.COMPLETED)
                .event(WorkflowEvent.GAP_SUCCESS)
                .and()

                // ANALYZING_GAP -> RETRYING
                .withExternal()
                .source(WorkflowState.ANALYZING_GAP).target(WorkflowState.RETRYING)
                .event(WorkflowEvent.GAP_FAILED)
                .and()

                // RETRYING -> PARSING
                .withExternal()
                .source(WorkflowState.RETRYING).target(WorkflowState.PARSING)
                .event(WorkflowEvent.RETRY)
                .and()

                // RETRYING -> FAILED
                .withExternal()
                .source(WorkflowState.RETRYING).target(WorkflowState.FAILED)
                .event(WorkflowEvent.FAIL)
                .and()

                // Admin force-retry: FAILED -> PARSING
                .withExternal()
                .source(WorkflowState.FAILED).target(WorkflowState.PARSING)
                .event(WorkflowEvent.FORCE_RETRY)
                .and()

                // CANCEL from any non-terminal state
                .withExternal()
                .source(WorkflowState.PENDING).target(WorkflowState.CANCELLED)
                .event(WorkflowEvent.CANCEL)
                .and()
                .withExternal()
                .source(WorkflowState.PARSING).target(WorkflowState.CANCELLED)
                .event(WorkflowEvent.CANCEL)
                .and()
                .withExternal()
                .source(WorkflowState.MATCHING).target(WorkflowState.CANCELLED)
                .event(WorkflowEvent.CANCEL)
                .and()
                .withExternal()
                .source(WorkflowState.ANALYZING_GAP).target(WorkflowState.CANCELLED)
                .event(WorkflowEvent.CANCEL)
                .and()
                .withExternal()
                .source(WorkflowState.RETRYING).target(WorkflowState.CANCELLED)
                .event(WorkflowEvent.CANCEL);
    }
}
