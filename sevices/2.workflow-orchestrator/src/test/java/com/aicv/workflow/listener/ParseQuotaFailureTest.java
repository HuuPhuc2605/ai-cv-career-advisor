package com.aicv.workflow.listener;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.service.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import java.nio.charset.StandardCharsets;
import static org.mockito.Mockito.*;

class ParseQuotaFailureTest {
    @Test void dailyQuotaFailureDoesNotEnterBusinessRetryLoop() throws Exception {
        var machine = mock(StateMachineService.class);
        var states = mock(WorkflowStateService.class);
        var retries = mock(RetryHandlerService.class);
        var channel = mock(Channel.class);
        when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().taskId("t").cvId("c")
            .currentState(WorkflowState.PARSING).retryCount(0).build());
        var properties = new MessageProperties();
        properties.setDeliveryTag(5);
        var message = new Message("{\"taskId\":\"t\",\"cvId\":\"c\",\"attempt\":0,\"reason\":\"LLM_QUOTA_EXHAUSTED\"}".getBytes(StandardCharsets.UTF_8), properties);
        new ParseEventListener(machine, states, retries, new ObjectMapper()).onCvParseFailed(message, channel);
        verify(machine).applyPermanentParseFailure("t", ErrorCode.PARSER_ERROR);
        verifyNoInteractions(retries);
        verify(channel).basicAck(5, false);
    }
}
