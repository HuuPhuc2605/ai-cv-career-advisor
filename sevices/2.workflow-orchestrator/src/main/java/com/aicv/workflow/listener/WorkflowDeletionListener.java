package com.aicv.workflow.listener;
import com.aicv.workflow.messaging.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import lombok.RequiredArgsConstructor;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.io.IOException;
import java.util.Map;
@Component @RequiredArgsConstructor
public class WorkflowDeletionListener {
 private final SupabaseClient client; private final ObjectMapper mapper;
 @RabbitListener(queues=QueueNames.QUEUE_ACCOUNT_DELETION_REQUESTED,ackMode="MANUAL")
 public void onDeletion(Message m,Channel channel)throws IOException{
  long tag=m.getMessageProperties().getDeliveryTag();
  try{var e=mapper.readTree(m.getBody());String user=e.path("userId").asText(),request=e.path("deletionRequestId").asText();
   java.util.UUID.fromString(user);if(request.isBlank())throw new IllegalArgumentException();
   client.rpc("workflow_delete_user",Map.of("p_user_id",user,"p_request_id",request),String.class);
   channel.basicAck(tag,false);
  }catch(IllegalArgumentException | com.fasterxml.jackson.core.JsonProcessingException e){channel.basicNack(tag,false,false);}
  catch(Exception e){channel.basicNack(tag,false,true);}
 }
}
