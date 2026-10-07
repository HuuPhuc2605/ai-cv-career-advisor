package com.aicv.workflow.repository;

import com.aicv.workflow.entity.WorkflowHistoryEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface WorkflowHistoryRepository extends JpaRepository<WorkflowHistoryEntity, Long> {

    List<WorkflowHistoryEntity> findByTaskIdOrderByCreatedAtAsc(String taskId);
}
