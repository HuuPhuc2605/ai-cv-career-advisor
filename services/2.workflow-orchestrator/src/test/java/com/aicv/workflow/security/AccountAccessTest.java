package com.aicv.workflow.security;

import com.aicv.workflow.messaging.SupabaseClient;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import jakarta.servlet.FilterChain;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AccountAccessTest {
    @Test void authorityComesFromCurrentOwnerStateAndBlockedTokenIsRejected() {
        var client=mock(SupabaseClient.class);
        var access=new AccountAccess(client);
        var old=UserPrincipal.create("11111111-1111-4111-8111-111111111111","synthetic@example.invalid","ADMIN");
        when(client.rpc(eq("user_access"),anyMap(),eq(Map.class))).thenReturn(Map.of("role","user","blocked",false));
        assertFalse(access.check(old).isAdmin());
        when(client.rpc(eq("user_access"),anyMap(),eq(Map.class))).thenReturn(Map.of("role","admin","blocked",true));
        assertNull(access.check(old));
        when(client.rpc(eq("user_access"),anyMap(),eq(Map.class))).thenReturn(Map.of("role","unknown","blocked",false));
        assertThrows(IllegalStateException.class,()->access.check(old));
    }

    @Test void directHttpFilterReturns403ForOldBlockedTokenAnd503ForStatusOutage() throws Exception {
        var tokens=mock(JwtTokenProvider.class);
        var accounts=mock(AccountAccess.class);
        var principal=UserPrincipal.create("11111111-1111-4111-8111-111111111111","synthetic@example.invalid","USER");
        when(tokens.validateAndExtract("old-token")).thenReturn(principal);
        var filter=new JwtAuthenticationFilter(tokens,accounts);
        var request=new MockHttpServletRequest("GET","/internal/workflows");
        request.addHeader("Authorization","Bearer old-token");
        var chain=mock(FilterChain.class);
        var response=new MockHttpServletResponse();
        filter.doFilterInternal(request,response,chain);
        assertEquals(403,response.getStatus());
        verifyNoInteractions(chain);
        when(accounts.check(principal)).thenThrow(new IllegalStateException("status outage"));
        response=new MockHttpServletResponse();
        filter.doFilterInternal(request,response,chain);
        assertEquals(503,response.getStatus());
        verifyNoInteractions(chain);
    }
}
