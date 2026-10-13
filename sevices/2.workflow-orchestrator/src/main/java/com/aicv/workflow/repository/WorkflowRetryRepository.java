package com.aicv.workflow.repository;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.messaging.SupabaseClient;
import org.springframework.data.domain.*;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository
public class WorkflowRetryRepository extends SupabaseRepository<WorkflowRetryEntity> {
    public WorkflowRetryRepository(SupabaseClient client) { super(client, "workflow_retries", WorkflowRetryEntity.class); }
    public List<WorkflowRetryEntity> findByTaskIdOrderByAttemptNumberAsc(String taskId) {
        return list("task_id=" + SupabaseClient.eq(taskId) + "&order=attempt_number.asc,id.asc");
    }
}
