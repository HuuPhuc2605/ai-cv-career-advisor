package com.aicv.workflow.controller;

import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.security.UserPrincipal;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
@RequiredArgsConstructor
public class AdminStatsController {
    private final SupabaseClient client;
    @GetMapping("/internal/admin/workflow/stats")
    public Map<?, ?> stats(@AuthenticationPrincipal UserPrincipal user) {
        return client.rpc("workflow_admin_stats", Map.of("p_actor", user.getUserId()), Map.class);
    }
}
