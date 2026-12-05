package com.aicv.workflow.service;

import com.aicv.workflow.messaging.*;
import com.aicv.workflow.entity.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

class OutboxPublisherTest {
 @Test void staleCommandIsNotPublishedEvenWhenStateMatches() throws Exception {
  var client=mock(SupabaseClient.class);
  var producer=mock(MessageProducer.class);
  var mapper=new ObjectMapper();
  var entry=new OutboxPublisher.Entry(1,"cv.parse.requested","t",mapper.readTree("{\"attempt\":0}"));
  when(client.rows(anyString(),eq(OutboxPublisher.Entry.class))).thenReturn(List.of(entry));
  when(client.rows(anyString(),eq(WorkflowEntity.class))).thenReturn(List.of(
      WorkflowEntity.builder().currentState(WorkflowState.PARSING).retryCount(1).build()));
  new OutboxPublisher(client,producer,mapper,mock(NotificationService.class)).publish();
  verifyNoInteractions(producer);
  verify(client).request(eq("PATCH"),startsWith("workflow_outbox?id="),any());
 }
 @Test void failedBrokerConfirmDoesNotMarkOutboxPublished() throws Exception {
  var client=mock(SupabaseClient.class);
  var producer=mock(MessageProducer.class);
  var mapper=new ObjectMapper();
  var entry=new OutboxPublisher.Entry(1,"cv.parse.requested","t",mapper.readTree("{\"attempt\":0}"));
  when(client.rows(anyString(),eq(OutboxPublisher.Entry.class))).thenReturn(List.of(entry));
  when(client.rows(anyString(),eq(WorkflowEntity.class))).thenReturn(List.of(
      WorkflowEntity.builder().currentState(WorkflowState.PARSING).retryCount(0).build()));
  doThrow(new IllegalStateException("no confirm")).when(producer).publishConfirmed(anyString(),any(),anyString());
  new OutboxPublisher(client,producer,mapper,mock(NotificationService.class)).publish();
  verify(client,never()).request(eq("PATCH"),anyString(),any());
 }
}
