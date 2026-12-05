package com.aicv.workflow.repository;
import com.aicv.workflow.messaging.SupabaseClient;
import com.aicv.workflow.common.*;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Repository;
import java.util.*;
@Repository @RequiredArgsConstructor
public class CvRepository {
 private final SupabaseClient client;
 public record Cv(String id,String userId,String fileUrl,String fileType) {}
 public Cv find(String id) {
  var rows=client.rows("cvs?select=id,user_id,file_url,file_type&deleted_at=is.null&id="+SupabaseClient.eq(id)+"&limit=1",Cv.class);
  if(rows.isEmpty()) throw AppException.notFound(ErrorCode.INVALID_PAYLOAD,"CV not found");
  return rows.get(0);
 }
 public Cv owned(String id,String owner) {
  Cv cv=find(id);if(!owner.equals(cv.userId()))throw AppException.forbidden(ErrorCode.FORBIDDEN,"CV does not belong to user");
  return cv;
 }
}
