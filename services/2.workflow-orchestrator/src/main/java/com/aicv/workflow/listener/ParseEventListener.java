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
public class ParseEventListener {
    private final StateMachineService machine;
    private final WorkflowStateService states;
    private final RetryHandlerService retries;
    private final ObjectMapper mapper;

    @RabbitListener(queues = QueueNames.QUEUE_CV_PARSED, ackMode = "MANUAL")
    public void onCvParsed(Message m, Channel c) throws IOException {
        process(m, c, false);
    }

    @RabbitListener(queues = QueueNames.QUEUE_CV_PARSE_FAILED, ackMode = "MANUAL")
    public void onCvParseFailed(Message m, Channel c) throws IOException {
        process(m, c, true);
    }

    private void process(Message m, Channel c, boolean failed) throws IOException {
        long tag = m.getMessageProperties().getDeliveryTag();
        try {
            JsonNode e = mapper.readTree(m.getBody());
            String id = e.path("taskId").asText();
            if (id.isBlank() || e.path("cvId").asText().isBlank())
                throw new IllegalArgumentException("Invalid parser event");
            var w = states.getWorkflow(id);
            if (!w.getCvId().equals(e.path("cvId").asText()))
                throw new IllegalArgumentException("CV mismatch");
            if (e.has("workflowGeneration")) {
                java.time.Instant generation;
                try {
                    generation = java.time.Instant.parse(e.path("workflowGeneration").asText());
                } catch (java.time.format.DateTimeParseException ex) {
                    throw new IllegalArgumentException("Invalid workflow generation");
                }
                if (!generation.equals(w.getStartedAt())) {
                    c.basicAck(tag, false);
                    return;
                }
            }
            // Parser echoes the workflow retry generation. Late results must not advance a
            // new attempt.
            if ((!e.has("attempt") && w.getRetryCount() > 0) ||
                    (e.has("attempt") && (!e.path("attempt").isIntegralNumber() ||
                            !e.path("attempt").canConvertToInt()
                            || e.path("attempt").asInt(-1) != w.getRetryCount()))) {
                c.basicAck(tag, false);
                return;
            }
            if (w.getCurrentState() == WorkflowState.PARSING) {
                if (failed) {
                    String reason = e.path("reason").asText(e.path("errorCode").asText());
                    if ("LLM_QUOTA_EXHAUSTED".equals(reason) || "LLM_MODEL_UNAVAILABLE".equals(reason))
                        machine.applyPermanentParseFailure(id, ErrorCode.PARSER_ERROR);
                    else
                        retries.handleFailure(id, "PARSING",
                                reason.contains("TIMEOUT") ? ErrorCode.PARSER_TIMEOUT : ErrorCode.PARSER_ERROR);
                } else {
                    if (!e.path("extractedData").isObject())
                        throw new IllegalArgumentException("Invalid extractedData");
                    machine.applyTransition(id, WorkflowEvent.PARSE_SUCCESS, "PARSER", null);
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
