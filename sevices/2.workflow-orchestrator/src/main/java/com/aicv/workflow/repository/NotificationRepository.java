package com.aicv.workflow.repository;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.messaging.SupabaseClient;
import org.springframework.data.domain.*;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository
public class NotificationRepository extends SupabaseRepository<NotificationEntity> {
    public NotificationRepository(SupabaseClient client) { super(client, "notifications", NotificationEntity.class); }
    public Page<NotificationEntity> findByUserIdOrderByCreatedAtDesc(String userId, Pageable p) {
        return page("user_id=" + SupabaseClient.eq(userId) + "&order=created_at.desc,id.asc", p);
    }
    public List<NotificationEntity> findByUserId(String userId) {
        return list("user_id=" + SupabaseClient.eq(userId) + "&order=id.asc");
    }
    public long countByType(NotificationType type) { return count("type=" + SupabaseClient.eq(type.name())); }
}
