package com.aicv.workflow.messaging;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

@Slf4j
@Component
@RequiredArgsConstructor
public class MessageProducer {

    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    private final SupabaseClient client;
    @org.springframework.beans.factory.annotation.Value("${MATCHER_EXCHANGE:career_matching}")
    private String matcherExchange;
    @org.springframework.beans.factory.annotation.Value("${PARSER_EXCHANGE:document_parsing}")
    private String parserExchange;

    public void send(String routingKey, Object payload, String taskId) {
        java.util.Map<String,Object> fields = new java.util.HashMap<>();
        fields.put("event_key", routingKey + ":" + taskId + ":" + java.util.UUID.randomUUID());
        fields.put("routing_key", routingKey); fields.put("task_id", taskId);
        fields.put("payload", objectMapper.valueToTree(payload));
        client.request("POST", "workflow_outbox", fields);
    }

    public void publishConfirmed(String routingKey, Object payload, String taskId) {
        try {
            String json = objectMapper.writeValueAsString(payload);
            String correlationId = (taskId != null) ? taskId : UUID.randomUUID().toString();

            Message message = MessageBuilder.withBody(json.getBytes(StandardCharsets.UTF_8))
                    .setDeliveryMode(org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT)
                    .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                    .setContentEncoding(StandardCharsets.UTF_8.name())
                    .setCorrelationId(correlationId)
                    .setHeader("taskId", taskId)
                    .setHeader("x-correlation-id", correlationId)
                    .build();

            CorrelationData correlationData = new CorrelationData(correlationId);

            log.info("Publishing message: exchange={}, routingKey={}, taskId={}",
                    QueueNames.EXCHANGE_WORKFLOW, routingKey, taskId);

            rabbitTemplate.send((RoutingKeys.RK_MATCHING_REQUESTED.equals(routingKey)
                    || "matching.jd.requested".equals(routingKey)
                    || "matching.reference.requested".equals(routingKey)) ? matcherExchange
                    : RoutingKeys.RK_CV_PARSE_REQUESTED.equals(routingKey) ? parserExchange : QueueNames.EXCHANGE_WORKFLOW,
                    routingKey, message, correlationData);
            var confirm = correlationData.getFuture().get(10, java.util.concurrent.TimeUnit.SECONDS);
            if (!confirm.isAck() || correlationData.getReturned() != null)
                throw new IllegalStateException("Broker rejected or returned message");
        } catch (Exception e) {
            log.error("Publish deferred: taskId={}, failureType={}", taskId, e.getClass().getSimpleName());
            if (e instanceof InterruptedException) Thread.currentThread().interrupt();
            throw new RuntimeException("AMQP delivery was not confirmed");
        }
    }
}
