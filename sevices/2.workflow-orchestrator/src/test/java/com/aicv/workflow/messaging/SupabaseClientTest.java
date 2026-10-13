package com.aicv.workflow.messaging;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.entity.WorkflowEntity;
import org.junit.jupiter.api.Test;
import java.net.http.*;
import java.time.Instant;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class SupabaseClientTest {
    @Test
    void modernSecretIsOnlySentAsApiKeyAndRowsMapSnakeCase() throws Exception {
        HttpClient http = mock(HttpClient.class);
        HttpResponse<String> response = mock(HttpResponse.class);
        when(response.statusCode()).thenReturn(200);
        when(response.body()).thenReturn("[{\"id\":\"task_1\",\"current_state\":\"PARSING\",\"started_at\":\"2026-10-06T00:00:00Z\"}]");
        when(http.send(any(HttpRequest.class), any(HttpResponse.BodyHandler.class))).thenAnswer(call -> {
            HttpRequest request = call.getArgument(0);
            assertEquals("sb_secret_test_only", request.headers().firstValue("apikey").orElseThrow());
            assertTrue(request.headers().firstValue("Authorization").isEmpty());
            return response;
        });
        SupabaseClient client = new SupabaseClient("https://example.supabase.co", "sb_secret_test_only", 1000, http);
        WorkflowEntity entity = client.rows("workflows?limit=1", WorkflowEntity.class).get(0);
        assertEquals("task_1", entity.getTaskId());
        assertEquals(Instant.parse("2026-10-06T00:00:00Z"), entity.getStartedAt());
        assertFalse(client.fields(entity).containsKey("progress"));
        assertEquals("task_1", client.fields(entity).get("id"));
        assertFalse(client.fields(entity).containsKey("task_id"));
    }

    @Test
    void providerErrorAndSecretAreNotExposed() throws Exception {
        HttpClient http = mock(HttpClient.class);
        HttpResponse<String> response = mock(HttpResponse.class);
        when(response.statusCode()).thenReturn(401);
        when(response.body()).thenReturn("private provider details");
        when(http.send(any(HttpRequest.class), any(HttpResponse.BodyHandler.class))).thenReturn(response);
        var client = new SupabaseClient("https://example.supabase.co", "sb_secret_test_only", 1000, http);
        AppException error = assertThrows(AppException.class, () -> client.rows("workflows", WorkflowEntity.class));
        assertEquals(503, error.getStatus().value());
        assertFalse(error.getMessage().contains("private"));
        assertFalse(error.getMessage().contains("sb_secret"));
    }

    @Test
    void concurrentTransitionIsReportedAsConflict() throws Exception {
        HttpClient http = mock(HttpClient.class);
        HttpResponse<String> response = mock(HttpResponse.class);
        when(response.statusCode()).thenReturn(409);
        when(http.send(any(HttpRequest.class), any(HttpResponse.BodyHandler.class))).thenReturn(response);
        var client = new SupabaseClient("https://example.supabase.co", "sb_secret_test_only", 1000, http);
        AppException error = assertThrows(AppException.class,
                () -> client.rpc("workflow_transition", Map.of(), WorkflowEntity.class));
        assertEquals(409, error.getStatus().value());
    }

    @Test
    void timeoutIsReportedWithoutLeakingExceptionDetails() throws Exception {
        HttpClient http = mock(HttpClient.class);
        when(http.send(any(HttpRequest.class), any(HttpResponse.BodyHandler.class)))
                .thenThrow(new HttpTimeoutException("sensitive details"));
        var client = new SupabaseClient("https://example.supabase.co", "sb_secret_test_only", 1000, http);
        assertEquals(503, assertThrows(AppException.class,
                () -> client.rows("workflows", WorkflowEntity.class)).getStatus().value());
    }

    @Test
    void filterValuesCannotInjectExtraQueryParameters() {
        assertEquals("eq.a%26status%3Deq.DONE", SupabaseClient.eq("a&status=eq.DONE"));
    }

    @Test
    void notificationBooleanMatchesIsReadColumn() {
        var client = new SupabaseClient("https://example.supabase.co", "sb_secret_test_only", 1000);
        var notification = client.decodeRows("[{\"is_read\":true}]",
                com.aicv.workflow.entity.NotificationEntity.class).get(0);
        assertTrue(notification.isRead());
        assertEquals(true, client.fields(notification).get("is_read"));
        assertFalse(client.fields(notification).containsKey("read"));
    }
}
