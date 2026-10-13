package com.aicv.workflow.listener;
import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.messaging.QueueNames;
import com.aicv.workflow.service.DlqAlertService;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import lombok.RequiredArgsConstructor;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.io.IOException;
@Component @RequiredArgsConstructor
public class DeadLetterListener {
 private final DlqAlertService alerts;private final ObjectMapper mapper;
 @RabbitListener(queues=QueueNames.QUEUE_DLQ_WORKFLOW,ackMode="MANUAL")
 public void onMessage(Message m,Channel c)throws IOException{
  long tag=m.getMessageProperties().getDeliveryTag();
  try{String task=null;
   try{task=mapper.readTree(m.getBody()).path("taskId").asText(null);}catch(Exception ignored){}
   alerts.processDlqMessage(task,"dlq.workflow",ErrorCode.SYSTEM_ERROR);c.basicAck(tag,false);
  }catch(Exception e){c.basicNack(tag,false,true);}
 }
}
