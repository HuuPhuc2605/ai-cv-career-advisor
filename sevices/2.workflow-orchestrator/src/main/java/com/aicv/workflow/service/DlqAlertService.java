package com.aicv.workflow.service;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.dto.events.DlqAlertEvent;
import com.aicv.workflow.entity.NotificationType;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class DlqAlertService {

    private final StringRedisTemplate redisTemplate;
    private final NotificationService notificationService;
    private final TaskDispatcherService taskDispatcherService;

    @Value("${app.workflow.dlq.warning-threshold:5}")
    private int warningThreshold;

    @Value("${app.workflow.dlq.critical-threshold:20}")
    private int criticalThreshold;

    @Value("${app.workflow.admin-ids:admin_001}")
    private String adminIdsConfig;

    public void processDlqMessage(String taskId, String queue, ErrorCode errorCode) {
        log.warn("Processing DLQ message for taskId={}, queue={}, errorCode={}", taskId, queue, errorCode);

        List<String> adminIds = Arrays.stream(adminIdsConfig.split(","))
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();

        // 1. Create sanitized SYSTEM_ALERT notification and broadcast via WebSocket to admins
        for (String adminId : adminIds) {
            notificationService.createNotification(
                    adminId,
                    taskId,
                    NotificationType.SYSTEM_ALERT,
                    "DLQ Warning: Task Failure",
                    "Task " + taskId + " encountered failure in queue: " + queue + " with errorCode: " + errorCode
            );
        }

        // 2. Rolling window counter in Redis
        long countInWindow = recordAndGetRollingCount();

        // 3. Evaluate threshold alerts
        if (countInWindow > criticalThreshold) {
            emitDlqAlert(taskId, queue, errorCode, "CRITICAL", countInWindow);
        } else if (countInWindow > warningThreshold) {
            emitDlqAlert(taskId, queue, errorCode, "WARNING", countInWindow);
        }
    }

    private long recordAndGetRollingCount() {
        try {
            long currentMinute = Instant.now().getEpochSecond() / 60;
            String currentKey = "dlq:count:" + currentMinute;

            Long count = redisTemplate.opsForValue().increment(currentKey);
            if (count != null && count == 1) {
                redisTemplate.expire(currentKey, Duration.ofMinutes(10));
            }

            long total = 0;
            for (int i = 0; i < 5; i++) {
                String key = "dlq:count:" + (currentMinute - i);
                String val = redisTemplate.opsForValue().get(key);
                if (val != null) {
                    try {
                        total += Long.parseLong(val);
                    } catch (NumberFormatException ignored) {}
                }
            }
            return total;
        } catch (Exception e) {
            log.warn("Redis error counting DLQ window, using fallback count 1: {}", e.getMessage());
            return 1;
        }
    }

    private void emitDlqAlert(String taskId, String queue, ErrorCode errorCode, String level, long countInWindow) {
        String alertThrottleKey = "dlq:alert:throttled:" + level;
        try {
            Boolean canAlert = redisTemplate.opsForValue().setIfAbsent(alertThrottleKey, "SENT", Duration.ofMinutes(5));
            if (Boolean.TRUE.equals(canAlert)) {
                DlqAlertEvent event = DlqAlertEvent.builder()
                        .taskId(taskId)
                        .queue(queue)
                        .errorCode(errorCode)
                        .alertLevel(level)
                        .countInWindow(countInWindow)
                        .occurredAt(Instant.now())
                        .build();

                taskDispatcherService.dispatchDlqAlert(event);
            }
        } catch (Exception e) {
            log.warn("Failed to check alert throttle in Redis: {}", e.getMessage());
        }
    }
}
