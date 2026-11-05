package com.aicv.workflow.service;

import com.aicv.workflow.messaging.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.scheduling.annotation.Scheduled;
import java.util.Map;
import java.time.Instant;

@Service
@RequiredArgsConstructor
@org.springframework.boot.autoconfigure.condition.ConditionalOnProperty(name = "app.workflow.outbox-enabled", havingValue = "true", matchIfMissing = true)
public class OutboxPublisher {
    private final SupabaseClient client;
    private final MessageProducer producer;
    private final ObjectMapper mapper;
    private final NotificationService notifications;

    public record Entry(long id, String routingKey, String taskId, JsonNode payload) {
    }

    @Scheduled(fixedDelayString = "${app.workflow.outbox-delay-ms:1000}")
    public void publish() {
        try {
            for (var e : client.rows(
                    "workflow_outbox?select=id,routing_key,task_id,payload&published_at=is.null&order=id.asc&limit=50",
                    Entry.class)) {
                if ("cv.parse.requested".equals(e.routingKey()) || "match.requested".equals(e.routingKey())) {
                    var rows = client.rows("workflows?select=*&id=" + SupabaseClient.eq(e.taskId()),
                            com.aicv.workflow.entity.WorkflowEntity.class);
                    String expected = "cv.parse.requested".equals(e.routingKey()) ? "PARSING" : "MATCHING";
                    boolean staleAttempt = !rows.isEmpty() &&
                            ((!e.payload().has("attempt") && rows.get(0).getRetryCount() > 0) ||
                                    (e.payload().has("attempt") && (!e.payload().path("attempt").isIntegralNumber() ||
                                            !e.payload().path("attempt").canConvertToInt() ||
                                            e.payload().path("attempt").asInt(-1) != rows.get(0).getRetryCount())));
                    boolean staleGeneration = !rows.isEmpty() && rows.get(0).getStartedAt() != null &&
                            e.payload().hasNonNull("occurredAt") &&
                            Instant.parse(e.payload().path("occurredAt").asText()).isBefore(rows.get(0).getStartedAt());
                    if (rows.isEmpty() || rows.get(0).getDeletedAt() != null || staleAttempt || staleGeneration
                            || !expected.equals(rows.get(0).getCurrentState().name())) {
                        client.request("PATCH", "workflow_outbox?id=" + SupabaseClient.eq(Long.toString(e.id())),
                                Map.of("published_at", Instant.now().toString()));
                        continue;
                    }
                }
                // Acknowledge after broker confirm. Crash after confirm may deliver twice;
                // consumers validate state.
                producer.publishConfirmed(e.routingKey(), e.payload(), e.taskId());
                client.request("PATCH", "workflow_outbox?id=" + SupabaseClient.eq(Long.toString(e.id())),
                        Map.of("published_at", Instant.now().toString()));
                if ("workflow.completed".equals(e.routingKey()) || "workflow.failed".equals(e.routingKey())) {
                    for (var notification : client.rows(
                            "notifications?select=*&task_id=" + SupabaseClient.eq(e.taskId())
                                    + "&order=created_at.desc&limit=1",
                            com.aicv.workflow.entity.NotificationEntity.class)) {
                        notifications.sendWebSocketNotification(notification);
                    }
                }
            }
        } catch (Exception e) {
            LoggerFactory.getLogger(getClass()).warn("Outbox publish deferred ({})", e.getClass().getSimpleName());
        }
    }
}
