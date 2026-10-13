package com.aicv.workflow.controller;
import com.aicv.workflow.common.ApiResponse;
import com.aicv.workflow.entity.WorkflowStatus;
import com.aicv.workflow.security.UserPrincipal;
import com.aicv.workflow.service.WorkflowApiService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
@RestController @RequestMapping("/internal/admin/workflows") @RequiredArgsConstructor
public class AdminWorkflowController {
 private final WorkflowApiService service;
 @GetMapping public ApiResponse<?> list(@RequestParam(required=false) WorkflowStatus status,@RequestParam(defaultValue="0") int page,@RequestParam(defaultValue="20") int size){return ApiResponse.success(service.adminListWorkflows(status,WorkflowController.page(page,size)));}
 @GetMapping("/stats") public ApiResponse<?> stats(){return ApiResponse.success(service.adminGetStats());}
 @PostMapping("/{id}/force-retry") public ApiResponse<?> retry(@PathVariable String id,@AuthenticationPrincipal UserPrincipal user){return ApiResponse.success(service.adminForceRetry(id,user));}
 @PostMapping("/{id}/cancel") public ApiResponse<?> cancel(@PathVariable String id,@AuthenticationPrincipal UserPrincipal user){return ApiResponse.success(service.cancelWorkflow(id,user));}
}
