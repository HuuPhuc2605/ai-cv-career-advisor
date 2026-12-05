package com.aicv.workflow.entity;

import lombok.*;

import java.time.Instant;

@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class NotificationEntity {

    @com.fasterxml.jackson.annotation.JsonProperty("is_read")
    public boolean isRead() { return isRead; }

    @com.fasterxml.jackson.annotation.JsonProperty("is_read")
    public void setRead(boolean value) { this.isRead = value; }


    private Long id;

    private String userId;

    private String taskId;


    private NotificationType type;

    private String title;

    private String content;

    @Builder.Default
    private boolean isRead = false;


    private Instant createdAt;
}
