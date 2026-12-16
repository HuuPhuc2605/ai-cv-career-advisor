package com.aicv.workflow.controller;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.security.UserPrincipal;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class ComparisonWorkflowControllerTest {
    @Test
    void refusesAmbiguousOrEmptyTargetsBeforePersistence() {
        SupabaseClient client = mock(SupabaseClient.class);
        var controller = new ComparisonWorkflowController(client);
        var user = UserPrincipal.create("owner", "", "USER");
        assertThrows(AppException.class, () -> controller.create(
            new ComparisonWorkflowController.Request(UUID.randomUUID(), "cv", List.of(), "ref", true), user));
        assertThrows(AppException.class, () -> controller.create(
            new ComparisonWorkflowController.Request(UUID.randomUUID(), "cv", List.of(), null, false), user));
    }

    @Test
    void forwardsBoundedJdListAndDeterministicComparisonId() {
        SupabaseClient client = mock(SupabaseClient.class);
        var controller = new ComparisonWorkflowController(client);
        UUID requestId = UUID.randomUUID();
        var body = new ComparisonWorkflowController.Request(requestId, "cv_rev", List.of("jd_1", "jd_2"), null, false);
        controller.create(body, UserPrincipal.create("owner", "", "USER"));
        controller.create(body, UserPrincipal.create("owner", "", "USER"));
        var captor = org.mockito.ArgumentCaptor.forClass(Map.class);
        verify(client, org.mockito.Mockito.times(2)).rpc(eq("workflow_comparison_create_serialized"), captor.capture(), eq(Map.class));
        Map<?, ?> params = captor.getValue();
        org.junit.jupiter.api.Assertions.assertEquals(List.of("jd_1", "jd_2"), params.get("p_jd_revision_ids"));
        org.junit.jupiter.api.Assertions.assertEquals("owner", params.get("p_user_id"));
        org.junit.jupiter.api.Assertions.assertEquals(false, params.get("p_all_careers"));
        org.junit.jupiter.api.Assertions.assertEquals(
            captor.getAllValues().get(0).get("p_comparison_id"), captor.getAllValues().get(1).get("p_comparison_id"));
    }

    @Test
    void acceptsCareerAllWithoutAnExplicitJdArray() {
        SupabaseClient client = mock(SupabaseClient.class);
        var controller = new ComparisonWorkflowController(client);
        var body = new ComparisonWorkflowController.Request(UUID.randomUUID(), "cv_rev", null, null, true);
        controller.create(body, UserPrincipal.create("owner", "", "USER"));
        var captor = org.mockito.ArgumentCaptor.forClass(Map.class);
        verify(client).rpc(eq("workflow_comparison_create_serialized"), captor.capture(), eq(Map.class));
        org.junit.jupiter.api.Assertions.assertEquals(List.of(), captor.getValue().get("p_jd_revision_ids"));
        org.junit.jupiter.api.Assertions.assertEquals(true, captor.getValue().get("p_all_careers"));
    }

    @Test
    void acceptsExplicitCareerWithoutAnExplicitJdArray() {
        SupabaseClient client = mock(SupabaseClient.class);
        var controller = new ComparisonWorkflowController(client);
        var body = new ComparisonWorkflowController.Request(UUID.randomUUID(), "cv_rev", null, "career_ref", false);
        controller.create(body, UserPrincipal.create("owner", "", "USER"));
        var captor = org.mockito.ArgumentCaptor.forClass(Map.class);
        verify(client).rpc(eq("workflow_comparison_create_serialized"), captor.capture(), eq(Map.class));
        org.junit.jupiter.api.Assertions.assertEquals(List.of(), captor.getValue().get("p_jd_revision_ids"));
        org.junit.jupiter.api.Assertions.assertEquals("career_ref", captor.getValue().get("p_reference_id"));
    }
}
