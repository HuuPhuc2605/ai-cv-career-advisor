package com.aicv.workflow.controller;

import com.aicv.workflow.common.*;
import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.security.UserPrincipal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Matching only begins after owned extraction revisions/target are confirmed. */
@RestController
@RequestMapping("/internal/workflows/matches")
@RequiredArgsConstructor
public class MatchingWorkflowController {
    private final SupabaseClient client;

    public record Request(
        @NotNull UUID requestId,
        @NotBlank @Size(max=200) String cvRevisionId,
        @Size(min=1,max=200) String jdRevisionId,
        @Size(min=1,max=200) String referenceId) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<?> create(@Valid @RequestBody Request request,
                                 @AuthenticationPrincipal UserPrincipal principal) {
        if ((request.jdRevisionId()==null)==(request.referenceId()==null)) {
            throw AppException.badRequest(ErrorCode.INVALID_PAYLOAD,
                "Provide exactly one JD revision or confirmed career reference");
        }
        String taskId="task_"+UUID.nameUUIDFromBytes((principal.getUserId()+":match:"+request.requestId())
            .getBytes(StandardCharsets.UTF_8)).toString().replace("-", "");
        Map<String,Object> params=new HashMap<>();
        params.put("p_task_id",taskId); params.put("p_user_id",principal.getUserId());
        params.put("p_cv_revision_id",request.cvRevisionId());
        boolean specific=request.jdRevisionId()!=null;
        params.put(specific?"p_jd_revision_id":"p_reference_id",
                   specific?request.jdRevisionId():request.referenceId());
        return ApiResponse.success(client.rpc(specific?"workflow_jd_create":"workflow_reference_create",
                                               params, Map.class));
    }
}
