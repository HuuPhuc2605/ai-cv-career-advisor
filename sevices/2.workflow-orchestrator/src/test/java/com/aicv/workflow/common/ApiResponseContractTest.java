package com.aicv.workflow.common;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class ApiResponseContractTest {
    @AfterEach
    void clearContext() {
        RequestContext.clear();
    }

    @Test
    void responseUsesIncomingUuidCorrelationAndContractVersion() {
        String requestId = UUID.randomUUID().toString();
        RequestContext.set(requestId);

        ApiResponse<Void> response = ApiResponse.error(ErrorCode.INVALID_PAYLOAD, "invalid");

        assertEquals(requestId, response.getMeta().getRequestId());
        assertEquals(1, response.getMeta().getVersion());
        assertEquals("INVALID_PAYLOAD", response.getError().getCode());
    }

    @Test
    void responseCreatesUuidWhenNoCorrelationWasProvided() {
        ApiResponse<Void> response = ApiResponse.success(null);

        assertDoesNotThrow(() -> UUID.fromString(response.getMeta().getRequestId()));
        assertEquals(1, response.getMeta().getVersion());
    }
}
