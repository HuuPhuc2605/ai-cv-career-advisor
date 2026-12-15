package com.aicv.workflow.repository;

import com.aicv.workflow.entity.*;
import com.aicv.workflow.messaging.SupabaseClient;
import org.springframework.data.domain.*;
import org.springframework.stereotype.Repository;
import java.util.*;

@Repository
public class WorkflowRepository extends SupabaseRepository<WorkflowEntity> {
    public WorkflowRepository(SupabaseClient client) {
        super(client, "workflows", WorkflowEntity.class);
    }

    public Optional<WorkflowEntity> findByTaskIdAndDeletedAtIsNull(String taskId) {
        return client.rows("workflows?select=*&deleted_at=is.null&id=" + SupabaseClient.eq(taskId) + "&limit=1", type)
                .stream().findFirst();
    }

    public Page<WorkflowEntity> findByUserIdAndDeletedAtIsNull(String userId, Pageable p) {
        return page("deleted_at=is.null&user_id=" + SupabaseClient.eq(userId) + "&order=started_at.desc,id.asc", p);
    }

    public List<WorkflowEntity> findByUserIdAndDeletedAtIsNull(String userId) {
        return list("deleted_at=is.null&user_id=" + SupabaseClient.eq(userId) + "&order=id.asc");
    }

    public Page<WorkflowEntity> findByDeletedAtIsNull(Pageable p) {
        return page("deleted_at=is.null&order=started_at.desc,id.asc", p);
    }

    public Page<WorkflowEntity> findByStatusAndDeletedAtIsNull(WorkflowStatus status, Pageable p) {
        return page("deleted_at=is.null&status=" + SupabaseClient.eq(status.name()) + "&order=started_at.desc,id.asc",
                p);
    }

    public List<WorkflowEntity> findByCurrentStateInAndDeletedAtIsNull(Collection<WorkflowState> states) {
        String joined = String.join(",", states.stream().map(Enum::name).toList());
        return list("deleted_at=is.null&current_state=in.(" + joined + ")&order=id.asc");
    }

    public long countByStatusAndDeletedAtIsNull(WorkflowStatus status) {
        return count("deleted_at=is.null&status=" + SupabaseClient.eq(status.name()));
    }

    @Override
    public WorkflowEntity save(WorkflowEntity entity) {
        Map<String, Object> fields = client.fields(entity);
        fields.remove("started_at");
        fields.remove("updated_at");
        return client.decodeRows(client.request("PATCH", "workflows?id="
                + SupabaseClient.eq(entity.getTaskId()), fields).body(), type).get(0);
    }

    public WorkflowEntity createWithHistory(WorkflowEntity entity) {
        requireRuntimeSchema();
        return client.rpc("workflow_create", Map.of("p_task_id", entity.getTaskId(),
                "p_user_id", entity.getUserId(), "p_cv_id", entity.getCvId()), type);
    }

    public WorkflowEntity transition(WorkflowEntity entity, WorkflowState expected, List<Map<String, Object>> history) {
        requireRuntimeSchema();
        Map<String, Object> args = new HashMap<>();
        args.put("p_task_id", entity.getTaskId());
        args.put("p_expected_state", expected.name());
        args.put("p_state", entity.getCurrentState().name());
        args.put("p_status", entity.getStatus().name());
        args.put("p_error_code", entity.getLastErrorCode() == null ? null : entity.getLastErrorCode().name());
        args.put("p_history", history);
        return client.rpc("workflow_transition", args, type);
    }

    private void requireRuntimeSchema() {
        var result = client.rpc("workflow_runtime_health", Map.of(), com.fasterxml.jackson.databind.JsonNode.class);
        if (result == null || !"ready".equals(result.path("status").asText()))
            throw new com.aicv.workflow.common.AppException(org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE,
                    com.aicv.workflow.common.ErrorCode.SYSTEM_ERROR, "Workflow runtime migration incomplete");
    }
}
