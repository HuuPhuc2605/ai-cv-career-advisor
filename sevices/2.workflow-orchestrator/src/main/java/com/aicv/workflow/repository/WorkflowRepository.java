package com.aicv.workflow.repository;

import com.aicv.workflow.entity.WorkflowEntity;
import com.aicv.workflow.entity.WorkflowState;
import com.aicv.workflow.entity.WorkflowStatus;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Collection;
import java.util.List;
import java.util.Optional;

@Repository
public interface WorkflowRepository extends JpaRepository<WorkflowEntity, String> {

    Optional<WorkflowEntity> findByTaskIdAndDeletedAtIsNull(String taskId);

    Page<WorkflowEntity> findByUserIdAndDeletedAtIsNull(String userId, Pageable pageable);

    List<WorkflowEntity> findByUserIdAndDeletedAtIsNull(String userId);

    Page<WorkflowEntity> findByDeletedAtIsNull(Pageable pageable);

    Page<WorkflowEntity> findByStatusAndDeletedAtIsNull(WorkflowStatus status, Pageable pageable);

    List<WorkflowEntity> findByCurrentStateInAndDeletedAtIsNull(Collection<WorkflowState> states);

    long countByStatusAndDeletedAtIsNull(WorkflowStatus status);
}
