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

    public void send(String routingKey, Object payload, String taskId) {
        try {
            String json = objectMapper.writeValueAsString(payload);
            String correlationId = (taskId != null) ? taskId : UUID.randomUUID().toString();

            Message message = MessageBuilder.withBody(json.getBytes(StandardCharsets.UTF_8))
                    .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                    .setContentEncoding(StandardCharsets.UTF_8.name())
                    .setCorrelationId(correlationId)
                    .setHeader("taskId", taskId)
                    .setHeader("x-correlation-id", correlationId)
                    .build();

            CorrelationData correlationData = new CorrelationData(correlationId);

            log.info("Publishing message: exchange={}, routingKey={}, taskId={}",
                    QueueNames.EXCHANGE_WORKFLOW, routingKey, taskId);

            rabbitTemplate.send(QueueNames.EXCHANGE_WORKFLOW, routingKey, message, correlationData);
        } catch (JsonProcessingException e) {
            log.error("Failed to serialize message payload for taskId={}", taskId, e);
            throw new RuntimeException("Failed to serialize AMQP message", e);
        }
    }
}
