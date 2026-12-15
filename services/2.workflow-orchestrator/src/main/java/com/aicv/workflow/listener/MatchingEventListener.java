package com.aicv.workflow.listener;

import com.aicv.workflow.common.*;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.messaging.QueueNames;
import com.aicv.workflow.service.*;
import com.fasterxml.jackson.databind.*;
import com.rabbitmq.client.Channel;
import lombok.RequiredArgsConstructor;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.io.IOException;

@Component
@RequiredArgsConstructor
public class MatchingEventListener {
    private final StateMachineService machine;
    private final WorkflowStateService states;
    private final RetryHandlerService retries;
    private final ObjectMapper mapper;

    @RabbitListener(queues = QueueNames.QUEUE_MATCHING_COMPLETED, ackMode = "MANUAL")
    public void onCompleted(Message m, Channel c) throws IOException {
        process(m, c, false);
    }

    @RabbitListener(queues = QueueNames.QUEUE_MATCHING_FAILED, ackMode = "MANUAL")
    public void onFailed(Message m, Channel c) throws IOException {
        process(m, c, true);
    }

    private void process(Message m, Channel c, boolean failed) throws IOException {
        long tag = m.getMessageProperties().getDeliveryTag();
        try {
            var e = mapper.readTree(m.getBody());
            String id = e.path("taskId").asText();
            if (id.isBlank())
                throw new IllegalArgumentException("Missing taskId");
            var w = states.getWorkflow(id);
            if ((!e.has("attempt") && w.getRetryCount() > 0) ||
                    (e.has("attempt") && (!e.path("attempt").isIntegralNumber() ||
                            !e.path("attempt").canConvertToInt()
                            || e.path("attempt").asInt(-1) != w.getRetryCount()))) {
                c.basicAck(tag, false);
                return;
            }
            if (w.getCurrentState() == WorkflowState.MATCHING) {
                if (failed) {
                    if (e.path("permanent").asBoolean(false))
                        machine.applyPermanentMatchingFailure(id, ErrorCode.MATCHER_ERROR);
                    else
                        retries.handleFailure(id, "MATCHING",
                                e.path("reason").asText().contains("TIMEOUT") ? ErrorCode.MATCHER_TIMEOUT
                                        : ErrorCode.MATCHER_ERROR);
                } else {
                    if (!e.path("recommendations").isArray() || !e.path("gaps").isArray())
                        throw new IllegalArgumentException("Invalid matching result");
                    machine.applyMatchingAndGapCompletion(id, "MATCHER");
                }
            }
            c.basicAck(tag, false);
        } catch (IllegalArgumentException | com.fasterxml.jackson.core.JsonProcessingException e) {
            c.basicNack(tag, false, false);
        } catch (AppException e) {
            c.basicNack(tag, false, e.getStatus() == org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE);
        } catch (Exception e) {
            c.basicNack(tag, false, true);
        }
    }
}
