package com.aicv.workflow.service;
import com.aicv.workflow.common.*;
import com.aicv.workflow.dto.CreateWorkflowRequest;
import com.aicv.workflow.entity.*;
import com.aicv.workflow.repository.*;
import com.aicv.workflow.security.UserPrincipal;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class WorkflowOwnershipTest {
 private final WorkflowStateService states=mock(WorkflowStateService.class);
 private final CvRepository cvs=mock(CvRepository.class);
 private final WorkflowApiService api=new WorkflowApiService(states,mock(StateMachineService.class),mock(TaskDispatcherService.class),mock(RetryHandlerService.class),mock(NotificationRepository.class),cvs);
 @Test void replayOfCreationReturnsSameWorkflowWithoutCreatingAgain(){
  when(states.getWorkflow(anyString())).thenAnswer(call->WorkflowEntity.builder()
   .taskId(call.getArgument(0)).cvId("c").userId("owner").currentState(WorkflowState.PARSING).build());
  var request=CreateWorkflowRequest.builder().cvId("c").requestId("c39959b2-29ea-4c50-b39e-2a8e9294d765").build();
  var user=UserPrincipal.create("owner","","USER");
  assertEquals(api.createWorkflow(request,user).getTaskId(),api.createWorkflow(request,user).getTaskId());
  verify(states,never()).createWorkflow(anyString(),anyString(),anyString());
 }
 @Test void reuseOfCreationIdentityForAnotherCvIsRejected(){
  when(states.getWorkflow(anyString())).thenReturn(WorkflowEntity.builder()
   .cvId("old-cv").userId("owner").currentState(WorkflowState.PARSING).build());
  var request=CreateWorkflowRequest.builder().cvId("new-cv").requestId("c39959b2-29ea-4c50-b39e-2a8e9294d765").build();
  assertThrows(AppException.class,()->api.createWorkflow(request,UserPrincipal.create("owner","","USER")));
  verify(states,never()).createWorkflow(anyString(),anyString(),anyString());
 }
 @Test void anotherUserCannotReadWorkflow(){
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().userId("owner").build());
  assertThrows(AppException.class,()->api.getWorkflowStatus("t",UserPrincipal.create("other","","USER")));
 }
 @Test void foreignCvDoesNotCreateWorkflow(){
  when(cvs.owned("c","other")).thenThrow(AppException.forbidden(ErrorCode.FORBIDDEN,"Denied"));
  assertThrows(AppException.class,()->api.createWorkflow(CreateWorkflowRequest.builder().cvId("c").build(),UserPrincipal.create("other","","USER")));
  verifyNoInteractions(states);
 }
 @Test void terminalWorkflowCannotBeCancelled(){
  when(states.getWorkflow("t")).thenReturn(WorkflowEntity.builder().userId("owner").currentState(WorkflowState.COMPLETED).build());
  assertThrows(AppException.class,()->api.cancelWorkflow("t",UserPrincipal.create("owner","","USER")));
 }
}
