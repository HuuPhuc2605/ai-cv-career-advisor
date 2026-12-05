package com.aicv.workflow.repository;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.messaging.SupabaseClient;
import org.springframework.data.domain.*;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository
public class WorkflowHistoryRepository extends SupabaseRepository<WorkflowHistoryEntity> {
    public WorkflowHistoryRepository(SupabaseClient client) { super(client, "workflow_histories", WorkflowHistoryEntity.class); }
    public List<WorkflowHistoryEntity> findByTaskIdOrderByCreatedAtAsc(String taskId) {
        return list("task_id=" + SupabaseClient.eq(taskId) + "&order=created_at.asc,id.asc");
    }
}
