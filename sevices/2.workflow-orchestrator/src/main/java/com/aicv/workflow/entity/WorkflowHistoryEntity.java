package com.aicv.workflow.entity;

import com.aicv.workflow.common.ErrorCode;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;

import java.time.Instant;

@Entity
@Table(name = "workflow_histories")
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class WorkflowHistoryEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "task_id", length = 100, nullable = false)
    private String taskId;

    @Enumerated(EnumType.STRING)
    @Column(name = "from_state", length = 50)
    private WorkflowState fromState;

    @Enumerated(EnumType.STRING)
    @Column(name = "to_state", length = 50, nullable = false)
    private WorkflowState toState;

    @Column(name = "event", length = 50)
    private String event;

    @Column(name = "triggered_by", length = 100)
    private String triggeredBy;

    @Enumerated(EnumType.STRING)
    @Column(name = "error_code", length = 50)
    private ErrorCode errorCode;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;
}
