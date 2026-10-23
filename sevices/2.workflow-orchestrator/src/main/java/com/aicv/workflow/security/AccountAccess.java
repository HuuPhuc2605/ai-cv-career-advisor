package com.aicv.workflow.security;

import com.aicv.workflow.messaging.SupabaseClient;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;
import java.util.Map;

/** User owner is authoritative; no JWT metadata/environment role may bypass revocation. */
@Component
@RequiredArgsConstructor
public class AccountAccess {
    private final SupabaseClient client;

    public UserPrincipal check(UserPrincipal principal) {
        Map<?, ?> access = client.rpc("user_access", Map.of("p_user_id", principal.getUserId()), Map.class);
        if (!(access.get("blocked") instanceof Boolean) || !("user".equals(access.get("role")) || "admin".equals(access.get("role")))) {
            throw new IllegalStateException("Account status unavailable");
        }
        if (Boolean.TRUE.equals(access.get("blocked"))) return null;
        return UserPrincipal.create(principal.getUserId(), principal.getEmail(), "admin".equals(access.get("role")) ? "ADMIN" : "USER");
    }
}
