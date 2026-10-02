package com.aicv.workflow.listener;

import com.aicv.workflow.common.ErrorCode;
import com.aicv.workflow.dto.events.CvParseFailedEvent;
import com.aicv.workflow.dto.events.CvParsedEvent;
import com.aicv.workflow.entity.WorkflowEntity;
import com.aicv.workflow.entity.WorkflowEvent;
import com.aicv.workflow.entity.WorkflowState;
import com.aicv.workflow.messaging.QueueNames;
import com.aicv.workflow.service.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Slf4j
@Component
@RequiredArgsConstructor
public class ParseEventListener {

    private final IdempotencyService idempotencyService;
    private final StateMachineService stateMachineService;
    private final TaskDispatcherService taskDispatcherService;
    private final RetryHandlerService retryHandlerService;
    private final WorkflowStateService stateService;
    private final ObjectMapper objectMapper;

    @RabbitListener(queues = QueueNames.QUEUE_CV_PARSED, ackMode = "MANUAL")
    public void onCvParsed(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        try {
            CvParsedEvent event = objectMapper.readValue(message.getBody(), CvParsedEvent.class);
            String taskId = event.getTaskId();
            log.info("Received cv.parsed for taskId={}", taskId);

            if (!idempotencyService.claim(taskId, "parse_success")) {
                log.info("Skipping duplicate cv.parsed for taskId={}", taskId);
                channel.basicAck(deliveryTag, false);
                return;
            }

            WorkflowEntity workflow = stateService.getWorkflow(taskId);
            if (workflow.getCurrentState() != WorkflowState.PARSING) {
                log.warn("Ignoring cv.parsed for taskId={} currently in state={}", taskId, workflow.getCurrentState());
                channel.basicAck(deliveryTag, false);
                return;
            }

            stateMachineService.applyTransition(taskId, WorkflowEvent.PARSE_SUCCESS, "PARSER", null);
            taskDispatcherService.dispatchMatchingTask(taskId, event.getCvId(), event.getExtractedData());

            idempotencyService.complete(taskId, "parse_success");
            channel.basicAck(deliveryTag, false);
        } catch (Exception e) {
            log.error("Error processing cv.parsed message", e);
            channel.basicNack(deliveryTag, false, false);
        }
    }

    @RabbitListener(queues = QueueNames.QUEUE_CV_PARSE_FAILED, ackMode = "MANUAL")
    public void onCvParseFailed(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        try {
            CvParseFailedEvent event = objectMapper.readValue(message.getBody(), CvParseFailedEvent.class);
            String taskId = event.getTaskId();
            ErrorCode errorCode = event.getErrorCode() != null ? event.getErrorCode() : ErrorCode.PARSER_ERROR;

            log.warn("Received cv.parse.failed for taskId={}, errorCode={}", taskId, errorCode);

            if (!idempotencyService.claim(taskId, "parse_failed")) {
                log.info("Skipping duplicate cv.parse.failed for taskId={}", taskId);
                channel.basicAck(deliveryTag, false);
                return;
            }

            retryHandlerService.handleFailure(taskId, "PARSING", errorCode);

            idempotencyService.complete(taskId, "parse_failed");
            channel.basicAck(deliveryTag, false);
        } catch (Exception e) {
            log.error("Error processing cv.parse.failed message", e);
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
