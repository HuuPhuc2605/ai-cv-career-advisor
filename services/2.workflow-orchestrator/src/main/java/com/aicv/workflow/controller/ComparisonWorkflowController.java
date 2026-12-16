package com.aicv.workflow.controller;

import com.aicv.workflow.common.ApiResponse;
import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.security.UserPrincipal;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Creates one durable parent for a bounded set of matching child workflows. */
@RestController
@RequestMapping("/internal/workflows/comparisons")
@RequiredArgsConstructor
public class ComparisonWorkflowController {
    private final SupabaseClient client;

    public record Request(
        @NotNull UUID requestId,
        @NotBlank @Size(max = 200) String cvRevisionId,
        @Size(max = 5) List<@NotBlank @Size(max = 200) String> jdRevisionIds,
        @Size(max = 200) String referenceId,
        boolean allCareers) {}

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<?> create(@Valid @RequestBody Request request,
                                 @AuthenticationPrincipal UserPrincipal principal) {
        List<String> jdRevisionIds = request.jdRevisionIds() == null ? List.of() : request.jdRevisionIds();
        int modes = jdRevisionIds.isEmpty() ? 0 : 1;
        if (request.referenceId() != null) modes++;
        if (request.allCareers()) modes++;
        if (modes != 1) {
            throw AppException.badRequest(ErrorCode.INVALID_PAYLOAD,
                "Provide JD revisions, one career reference, or all careers");
        }
        if (!request.allCareers() && request.jdRevisionIds().isEmpty()
            && request.referenceId() == null) {
            throw AppException.badRequest(ErrorCode.INVALID_PAYLOAD,
                "At least one comparison target is required");
        }
        String comparisonId = "cmp_" + UUID.nameUUIDFromBytes(
            (principal.getUserId() + ":comparison:" + request.requestId())
                .getBytes(StandardCharsets.UTF_8)).toString().replace("-", "");
        Map<String, Object> params = new HashMap<>();
        params.put("p_comparison_id", comparisonId);
        params.put("p_user_id", principal.getUserId());
        params.put("p_cv_revision_id", request.cvRevisionId());
        params.put("p_jd_revision_ids", jdRevisionIds);
        params.put("p_reference_id", request.referenceId());
        params.put("p_all_careers", request.allCareers());
        return ApiResponse.success(client.rpc("workflow_comparison_create_serialized", params, Map.class));
    }
}
