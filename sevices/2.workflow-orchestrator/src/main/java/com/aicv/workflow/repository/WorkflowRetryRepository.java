package com.aicv.workflow.repository;

import com.aicv.workflow.entity.WorkflowRetryEntity;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface WorkflowRetryRepository extends JpaRepository<WorkflowRetryEntity, Long> {

    List<WorkflowRetryEntity> findByTaskIdOrderByAttemptNumberAsc(String taskId);
}
