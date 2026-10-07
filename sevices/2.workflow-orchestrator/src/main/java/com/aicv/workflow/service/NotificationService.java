package com.aicv.workflow.service;

import com.aicv.workflow.entity.NotificationEntity;
import com.aicv.workflow.entity.NotificationType;
import com.aicv.workflow.repository.NotificationRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class NotificationService {

    private final NotificationRepository notificationRepository;
    private final SimpMessagingTemplate messagingTemplate;

    @Transactional
    public NotificationEntity createNotification(String userId, String taskId, NotificationType type,
                                                 String title, String content) {
        NotificationEntity entity = NotificationEntity.builder()
                .userId(userId)
                .taskId(taskId)
                .type(type)
                .title(title)
                .content(content)
                .isRead(false)
                .createdAt(Instant.now())
                .build();

        NotificationEntity saved = notificationRepository.save(entity);

        // Send via WebSocket
        sendWebSocketNotification(saved);

        return saved;
    }

    public void sendWebSocketNotification(NotificationEntity notification) {
        try {
            if (notification.getTaskId() != null) {
                messagingTemplate.convertAndSend("/topic/workflows/" + notification.getTaskId(), notification);
            }
            if (notification.getUserId() != null) {
                messagingTemplate.convertAndSend("/topic/users/" + notification.getUserId(), notification);
            }
            if (notification.getType() == NotificationType.SYSTEM_ALERT) {
                messagingTemplate.convertAndSend("/topic/admin/alerts", notification);
            }
        } catch (Exception e) {
            log.warn("Failed to deliver WebSocket message for notificationId={}: {}",
                    notification.getId(), e.getMessage());
        }
    }

    @Transactional
    public void redactUserNotifications(String userId) {
        List<NotificationEntity> notifications = notificationRepository.findByUserId(userId);
        for (NotificationEntity notif : notifications) {
            notif.setTitle(null);
            notif.setContent(null);
            notificationRepository.save(notif);
        }
        log.info("Redacted title and content for {} notifications belonging to userId={}", notifications.size(), userId);
    }
}
