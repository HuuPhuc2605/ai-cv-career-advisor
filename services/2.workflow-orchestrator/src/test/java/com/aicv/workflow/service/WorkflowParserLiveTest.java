package com.aicv.workflow.service;

import com.aicv.workflow.entity.*;
import com.aicv.workflow.repository.CvRepository;
import com.aicv.workflow.messaging.*;
import com.fasterxml.jackson.databind.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import java.time.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

/** Core orchestration E2E, not an HTTP/JWT test. Never changes the source CV/object. */
@SpringBootTest(properties={"app.workflow.recovery-enabled=false","app.workflow.outbox-enabled=false"})
@EnabledIfEnvironmentVariable(named="WORKFLOW_PARSER_LIVE_TESTS",matches="true")
class WorkflowParserLiveTest {
 @Autowired SupabaseClient client;
 @Autowired CvRepository cvs;
 @Autowired WorkflowStateService states;
 @Autowired StateMachineService machine;
 @Autowired MessageProducer producer;
 @Autowired NotificationService notifications;
 @Autowired ObjectMapper mapper;

 @Test void workflowDispatchParserCommitAndResultTransition() throws Exception {
  String sourceId=System.getenv("WORKFLOW_PARSER_TEST_CV_ID");
  assumeTrue(sourceId!=null && !sourceId.isBlank(),"Configure a user-authorized test CV ID");
  var health=client.rpc("workflow_runtime_health",Map.of(),JsonNode.class);
  assertEquals("ready",health.path("status").asText(),"Workflow runtime migration required");
  // Do not relay unrelated pending commands from this integration test.
  assumeTrue(client.rows("workflow_outbox?select=id&published_at=is.null&limit=1",JsonNode.class).isEmpty(),
      "Pending production commands exist; use a dedicated test project");
  var source=cvs.find(sourceId);
  String suffix=UUID.randomUUID().toString().replace("-", "");
  String cvId="e2e_cv_"+suffix, taskId="e2e_task_"+suffix;
  try {
   client.request("POST","cvs",Map.of("id",cvId,"user_id",source.userId(),
       "file_url",source.fileUrl(),"file_type",source.fileType(),"version",1));
   states.createWorkflow(taskId,source.userId(),cvId);
   machine.applyTransition(taskId,WorkflowEvent.START,"E2E",null);
   var commands=client.rows("workflow_outbox?select=*&task_id="+SupabaseClient.eq(taskId),JsonNode.class);
   assertEquals(1,commands.size(),"START must enqueue one durable command");
   new OutboxPublisher(client,producer,mapper,notifications).publish();
   Instant deadline=Instant.now().plusSeconds(180);
   WorkflowEntity workflow;
   do {
    workflow=states.getWorkflow(taskId);
    if(workflow.getCurrentState()==WorkflowState.MATCHING || workflow.getCurrentState()==WorkflowState.FAILED)break;
    Thread.sleep(500);
   } while(Instant.now().isBefore(deadline));
   assertEquals(WorkflowState.MATCHING,workflow.getCurrentState(),
       "Parser must return a valid result before the deadline; inspect sanitized failure code");
   var jobs=client.rows("parser_jobs?select=id,state&task_id="+SupabaseClient.eq(taskId),JsonNode.class);
   assertEquals(1,jobs.size()); assertEquals("COMPLETED",jobs.get(0).path("state").asText());
   List<JsonNode> outbox;
   do {
    outbox=client.rows("parser_outbox?select=id,sent_at&job_id="+SupabaseClient.eq(jobs.get(0).path("id").asText()),JsonNode.class);
    if(outbox.size()==1 && outbox.get(0).hasNonNull("sent_at"))break;
    Thread.sleep(500);
   } while(Instant.now().isBefore(deadline));
   assertEquals(1,outbox.size()); assertTrue(outbox.get(0).hasNonNull("sent_at"));
   assertEquals(1,client.rows("cv_analyses?select=id&task_id="+SupabaseClient.eq(taskId),JsonNode.class).size());
   assertEquals(1,states.getHistories(taskId).stream().filter(h->"PARSE_SUCCESS".equals(h.getEvent())).count());
   // Matcher command remains pending: this test covers Service2/4, never invokes Matcher.
  } finally {
   for(var job:client.rows("parser_jobs?select=id&task_id="+SupabaseClient.eq(taskId),JsonNode.class))
    client.request("DELETE","parser_outbox?job_id="+SupabaseClient.eq(job.path("id").asText()),null);
   client.request("DELETE","parser_jobs?task_id="+SupabaseClient.eq(taskId),null);
   for(String table:List.of("cv_analyses","workflow_outbox","workflow_retries","workflow_histories","notifications"))
    client.request("DELETE",table+"?task_id="+SupabaseClient.eq(taskId),null);
   client.request("DELETE","workflows?id="+SupabaseClient.eq(taskId),null);
   client.request("DELETE","cvs?id="+SupabaseClient.eq(cvId),null);
  }
 }
}
