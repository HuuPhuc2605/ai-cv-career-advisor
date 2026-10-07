package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;

import java.time.Instant;

@Entity
@Table(name = "workflow_retries", uniqueConstraints = {
        @UniqueConstraint(name = "uq_workflow_retries_attempt", columnNames = {"task_id", "attempt_number"})
})
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowRetryEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "task_id", length = 100, nullable = false)
    private String taskId;

    @Column(name = "attempt_number", nullable = false)
    private int attemptNumber;

    @Column(name = "failed_step", length = 100)
    private String failedStep;

    @Enumerated(EnumType.STRING)
    @Column(name = "error_code", length = 50)
    private ErrorCode errorCode;

    @Column(name = "next_retry_at")
    private Instant nextRetryAt;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;
}
