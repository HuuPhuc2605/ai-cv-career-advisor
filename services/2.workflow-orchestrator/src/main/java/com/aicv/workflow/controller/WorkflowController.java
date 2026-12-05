package com.aicv.workflow.controller;

import com.aicv.workflow.common.*;
import com.aicv.workflow.dto.*;
import com.aicv.workflow.security.UserPrincipal;
import com.aicv.workflow.service.WorkflowApiService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/internal/workflows")
@RequiredArgsConstructor
public class WorkflowController {
  private final WorkflowApiService service;

  public static PageRequest page(int page, int size) {
    if (page < 0 || size < 1 || size > 100)
      throw AppException.badRequest(ErrorCode.INVALID_PAYLOAD, "page >= 0 and size 1..100 required");
    return PageRequest.of(page, size);
  }

  @PostMapping
  @ResponseStatus(HttpStatus.CREATED)
  public ApiResponse<WorkflowResponse> create(@Valid @RequestBody CreateWorkflowRequest body,
      @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.createWorkflow(body, user));
  }

  @GetMapping
  public ApiResponse<?> list(@AuthenticationPrincipal UserPrincipal user, @RequestParam(defaultValue = "0") int page,
      @RequestParam(defaultValue = "20") int size) {
    return ApiResponse.success(service.listUserWorkflows(user, page(page, size)));
  }

  @GetMapping("/{id}")
  public ApiResponse<?> get(@PathVariable String id, @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.getWorkflowStatus(id, user));
  }

  @GetMapping("/{id}/history")
  public ApiResponse<?> history(@PathVariable String id, @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.getWorkflowHistory(id, user));
  }

  @GetMapping("/{id}/retries")
  public ApiResponse<?> retries(@PathVariable String id, @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.getWorkflowRetries(id, user));
  }

  @PostMapping("/{id}/cancel")
  public ApiResponse<?> cancel(@PathVariable String id, @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.cancelWorkflow(id, user));
  }

  @PostMapping("/{id}/retry")
  public ApiResponse<?> retry(@PathVariable String id, @AuthenticationPrincipal UserPrincipal user) {
    return ApiResponse.success(service.retryWorkflow(id, user));
  }
}
