package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.Instant;

@Entity
@Table(name = "workflows")
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowEntity {

    @Id
    @Column(name = "task_id", length = 100, nullable = false)
    private String taskId;

    @Column(name = "user_id", length = 100, nullable = false)
    private String userId;

    @Column(name = "cv_id", length = 100, nullable = false)
    private String cvId;

    @Enumerated(EnumType.STRING)
    @Column(name = "current_state", length = 50, nullable = false)
    @Builder.Default
    private WorkflowState currentState = WorkflowState.PENDING;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 50, nullable = false)
    @Builder.Default
    private WorkflowStatus status = WorkflowStatus.QUEUED;

    @Column(name = "retry_count", nullable = false)
    @Builder.Default
    private int retryCount = 0;

    @Enumerated(EnumType.STRING)
    @Column(name = "last_error_code", length = 50)
    private ErrorCode lastErrorCode;

    @CreationTimestamp
    @Column(name = "started_at", nullable = false, updatable = false)
    private Instant startedAt;

    @Column(name = "completed_at")
    private Instant completedAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    public int getProgress() {
        if (currentState == null) {
            return 0;
        }
        return switch (currentState) {
            case PENDING -> 0;
            case PARSING -> 20;
            case MATCHING -> 60;
            case ANALYZING_GAP -> 80;
            case COMPLETED -> 100;
            case RETRYING -> 20;
            case FAILED, CANCELLED -> 0;
        };
    }
}
