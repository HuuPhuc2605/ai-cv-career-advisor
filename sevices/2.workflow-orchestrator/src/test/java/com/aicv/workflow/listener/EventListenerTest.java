package com.aicv.workflow.listener;
import com.aicv.workflow.common.*;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.service.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
class EventListenerTest {
 private final WorkflowStateService states=mock(WorkflowStateService.class);
 private final StateMachineService machine=mock(StateMachineService.class);
 private final RetryHandlerService retry=mock(RetryHandlerService.class);
 private final Channel channel=mock(Channel.class);
 private Message message(String json){var p=new MessageProperties();p.setDeliveryTag(1);return new Message(json.getBytes(java.nio.charset.StandardCharsets.UTF_8),p);}
 private ParseEventListener parser(){return new ParseEventListener(machine,states,retry,new ObjectMapper());}
 @Test void parserContractWithoutSuccessFlagTransitions()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"extractedData\":{}}"),channel);
  verify(machine).applyTransition("t",WorkflowEvent.PARSE_SUCCESS,"PARSER",null);verify(channel).basicAck(1,false);
 }
 @Test void duplicateAfterCommitDoesNotRepeatTransition()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").currentState(WorkflowState.MATCHING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"extractedData\":{}}"),channel);
  verifyNoInteractions(machine);verify(channel).basicAck(1,false);
 }
 @Test void staleParserAttemptIsAcknowledgedWithoutTransition()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").retryCount(1).currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"attempt\":0,\"extractedData\":{}}"),channel);
  verifyNoInteractions(machine,retry);verify(channel).basicAck(1,false);
 }
 @Test void currentParserAttemptTransitions()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").retryCount(1).currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"attempt\":1,\"extractedData\":{}}"),channel);
  verify(machine).applyTransition("t",WorkflowEvent.PARSE_SUCCESS,"PARSER",null);verify(channel).basicAck(1,false);
 }
 @Test void timeoutReasonMapsAndNoRedisClaimSuppressesLaterAttempts()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").currentState(WorkflowState.PARSING).build());
  var m=message("{\"taskId\":\"t\",\"cvId\":\"c\",\"reason\":\"LLM_TIMEOUT\"}");
  parser().onCvParseFailed(m,channel);parser().onCvParseFailed(m,channel);
  verify(retry,times(2)).handleFailure("t","PARSING",ErrorCode.PARSER_TIMEOUT);
 }
 @Test void providerOutageRequeuesWithoutAcknowledging()throws Exception{
  when(states.getWorkflow("t")).thenThrow(new AppException(org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE,ErrorCode.SYSTEM_ERROR,"unavailable"));
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\"}"),channel);
  verify(channel).basicNack(1,false,true);verify(channel,never()).basicAck(anyLong(),anyBoolean());
 }
 @Test void malformedEventIsDeadLettered()throws Exception{
  parser().onCvParsed(message("bad-json"),channel);verify(channel).basicNack(1,false,false);
 }
 @Test void missingAttemptCannotAdvanceRetriedWorkflow()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").retryCount(1).currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"extractedData\":{}}"),channel);
  verifyNoInteractions(machine,retry);verify(channel).basicAck(1,false);
 }
 @Test void nullExtractedDataIsDeadLettered()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"extractedData\":null}"),channel);
  verifyNoInteractions(machine);verify(channel).basicNack(1,false,false);
 }
 @Test void fractionalAttemptCannotBeTruncatedToCurrentAttempt()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").retryCount(1).currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"attempt\":1.5,\"extractedData\":{}}"),channel);
  verifyNoInteractions(machine);verify(channel).basicAck(1,false);
 }
 @Test void oldGenerationCannotAdvanceAdminRestartAtAttemptZero()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().cvId("c").retryCount(0)
      .startedAt(java.time.Instant.parse("2026-10-07T04:00:00Z")).currentState(WorkflowState.PARSING).build());
  parser().onCvParsed(message("{\"taskId\":\"t\",\"cvId\":\"c\",\"attempt\":0,\"workflowGeneration\":\"2026-10-07T03:00:00Z\",\"extractedData\":{}}"),channel);
  verifyNoInteractions(machine);verify(channel).basicAck(1,false);
 }
 @Test void matcherActualContractCompletes()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().currentState(WorkflowState.MATCHING).build());
  new MatchingEventListener(machine,states,retry,new ObjectMapper()).onCompleted(message("{\"taskId\":\"t\",\"recommendations\":[],\"gaps\":[]}"),channel);
  verify(machine).applyMatchingAndGapCompletion("t","MATCHER");verify(channel).basicAck(1,false);
 }
 @Test void staleMatcherResultCannotCompleteRetriedWorkflow()throws Exception{
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().retryCount(1).currentState(WorkflowState.MATCHING).build());
  new MatchingEventListener(machine,states,retry,new ObjectMapper()).onCompleted(message("{\"taskId\":\"t\",\"attempt\":0,\"recommendations\":[],\"gaps\":[]}"),channel);
  verifyNoInteractions(machine);verify(channel).basicAck(1,false);
 }
}
