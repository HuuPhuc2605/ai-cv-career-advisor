package com.aicv.workflow.service;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Service
@RequiredArgsConstructor
public class IdempotencyService {

    private final StringRedisTemplate redisTemplate;

    @Value("${app.workflow.idempotency.ttl-hours:24}")
    private int ttlHours;

    // In-memory fallback if Redis is temporarily unreachable
    private final ConcurrentHashMap<String, String> localFallbackMap = new ConcurrentHashMap<>();

    private String buildKey(String taskId, String step) {
        return "idemp:" + taskId + ":" + step;
    }

    /**
     * Atomically claims an event execution. Returns true if claimed, false if already claimed/completed.
     */
    public boolean claim(String taskId, String step) {
        String key = buildKey(taskId, step);
        try {
            Boolean success = redisTemplate.opsForValue().setIfAbsent(key, "CLAIMED", Duration.ofHours(ttlHours));
            boolean claimed = Boolean.TRUE.equals(success);
            if (!claimed) {
                log.warn("Duplicate event detected, claim denied for taskId={}, step={}", taskId, step);
            }
            return claimed;
        } catch (Exception e) {
            log.warn("Redis unavailable for claim, using fallback for key={}: {}", key, e.getMessage());
            return localFallbackMap.putIfAbsent(key, "CLAIMED") == null;
        }
    }

    /**
     * Marks execution as completed after database transaction commit.
     */
    public void complete(String taskId, String step) {
        String key = buildKey(taskId, step);
        try {
            redisTemplate.opsForValue().set(key, "COMPLETED", Duration.ofHours(ttlHours));
        } catch (Exception e) {
            log.warn("Redis unavailable for complete key={}: {}", key, e.getMessage());
            localFallbackMap.put(key, "COMPLETED");
        }
    }

    /**
     * Releases claim if processing or transaction failed, allowing retry.
     */
    public void release(String taskId, String step) {
        String key = buildKey(taskId, step);
        try {
            redisTemplate.delete(key);
        } catch (Exception e) {
            log.warn("Redis unavailable for release key={}: {}", key, e.getMessage());
            localFallbackMap.remove(key);
        }
    }
}
