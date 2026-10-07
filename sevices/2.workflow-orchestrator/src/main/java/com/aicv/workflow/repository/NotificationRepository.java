package com.aicv.workflow.repository;

import com.aicv.workflow.entity.NotificationEntity;
import com.aicv.workflow.entity.NotificationType;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface NotificationRepository extends JpaRepository<NotificationEntity, Long> {

    Page<NotificationEntity> findByUserIdOrderByCreatedAtDesc(String userId, Pageable pageable);

    List<NotificationEntity> findByUserId(String userId);

    long countByType(NotificationType type);
}
