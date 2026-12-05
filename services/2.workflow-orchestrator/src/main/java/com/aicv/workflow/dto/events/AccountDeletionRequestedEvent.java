package com.aicv.workflow.dto.events;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AccountDeletionRequestedEvent {

    private String deletionRequestId;
    private String userId;
    private Instant requestedAt;
}
