package com.aicv.workflow.config;
import com.aicv.workflow.messaging.SupabaseClient;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.actuate.health.*;
import org.springframework.stereotype.Component;
@Component @RequiredArgsConstructor
public class SupabaseHealthIndicator implements HealthIndicator {
 private final SupabaseClient client;
 public Health health(){
  try{var result=client.rpc("workflow_runtime_health",java.util.Map.of(),com.fasterxml.jackson.databind.JsonNode.class);
   if(result==null || !"ready".equals(result.path("status").asText()))throw new IllegalStateException();
   return Health.up().build();}
  catch(Exception e){return Health.down().withDetail("reason","Apply runtime migrations003/004 and check Supabase credentials").build();}
 }
}
