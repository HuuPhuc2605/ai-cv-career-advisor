package com.aicv.workflow.dto.events;

import com.aicv.workflow.common.ErrorCode;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AccountDeletionAckEvent {

    private String deletionRequestId;
    private String service;
    private boolean success;
    private ErrorCode errorCode;
    private Instant completedAt;
}
