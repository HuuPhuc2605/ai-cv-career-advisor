package com.aicv.workflow.controller;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.security.UserPrincipal;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class MatchingWorkflowControllerTest {
    @Test void refusesMissingOrAmbiguousTargetBeforePersistence() {
        SupabaseClient client=mock(SupabaseClient.class);
        var controller=new MatchingWorkflowController(client);
        var user=UserPrincipal.create("owner","","USER");
        assertThrows(AppException.class,()->controller.create(
            new MatchingWorkflowController.Request(UUID.randomUUID(),"cv",null,null),user));
        assertThrows(AppException.class,()->controller.create(
            new MatchingWorkflowController.Request(UUID.randomUUID(),"cv","jd","ref"),user));
        verifyNoInteractions(client);
    }
    @Test void bindsReplayIdentityToOwnerAndDispatchesCorrectMode() {
        SupabaseClient client=mock(SupabaseClient.class);
        var controller=new MatchingWorkflowController(client);
        UUID request=UUID.randomUUID();
        var body=new MatchingWorkflowController.Request(request,"cv",null,"reference");
        controller.create(body,UserPrincipal.create("owner","","USER"));
        controller.create(body,UserPrincipal.create("owner","","USER"));
        var captor=org.mockito.ArgumentCaptor.forClass(Map.class);
        verify(client,times(2)).rpc(eq("workflow_reference_create"),captor.capture(),eq(Map.class));
        assertEquals(captor.getAllValues().get(0),captor.getAllValues().get(1));
        assertEquals("owner",captor.getValue().get("p_user_id"));
        assertFalse(captor.getValue().containsKey("p_jd_revision_id"));
    }
}
