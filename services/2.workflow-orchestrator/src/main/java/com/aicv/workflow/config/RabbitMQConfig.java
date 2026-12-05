package com.aicv.workflow.config;

import com.aicv.workflow.messaging.QueueNames;
import com.aicv.workflow.messaging.RoutingKeys;
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.HashMap;
import java.util.Map;

@Configuration
public class RabbitMQConfig {

    @Bean
    public DirectExchange matcherExchange(@org.springframework.beans.factory.annotation.Value("${MATCHER_EXCHANGE:career_matching}") String name) {
        return new DirectExchange(name,true,false);
    }
    @Bean public DirectExchange parserExchange(@org.springframework.beans.factory.annotation.Value("${PARSER_EXCHANGE:document_parsing}") String name) {
        return new DirectExchange(name,true,false);
    }
    @Bean public Binding parserSuccessBinding(Queue cvParsedQueue, DirectExchange parserExchange) {
        return BindingBuilder.bind(cvParsedQueue).to(parserExchange).with(RoutingKeys.RK_CV_PARSED);
    }
    @Bean public Binding parserFailureBinding(Queue cvParseFailedQueue, DirectExchange parserExchange) {
        return BindingBuilder.bind(cvParseFailedQueue).to(parserExchange).with(RoutingKeys.RK_CV_PARSE_FAILED);
    }
    @Bean public Queue parserRequestQueue() {return QueueBuilder.durable("document-parser.requests").build();}
    @Bean public Binding parserRequestBinding(Queue parserRequestQueue, DirectExchange parserExchange) {
        return BindingBuilder.bind(parserRequestQueue).to(parserExchange).with(RoutingKeys.RK_CV_PARSE_REQUESTED);
    }
    @Bean public Queue matcherRequestQueue() {return QueueBuilder.durable("matcher.match.requested").build();}
    @Bean public Binding matcherRequestBinding(Queue matcherRequestQueue, DirectExchange matcherExchange) {
        return BindingBuilder.bind(matcherRequestQueue).to(matcherExchange).with(RoutingKeys.RK_MATCHING_REQUESTED);
    }
    @Bean public Binding matcherResultBinding(Queue matchingCompletedQueue, DirectExchange matcherExchange) {
        return BindingBuilder.bind(matchingCompletedQueue).to(matcherExchange).with(RoutingKeys.RK_MATCHING_COMPLETED);
    }
    @Bean public Binding matcherFailureBinding(Queue matchingFailedQueue, DirectExchange matcherExchange) {
        return BindingBuilder.bind(matchingFailedQueue).to(matcherExchange).with(RoutingKeys.RK_MATCHING_FAILED);
    }
    @Bean public Binding matcherV2ResultBinding(Queue matchingCompletedQueue, DirectExchange matcherExchange) {
        return BindingBuilder.bind(matchingCompletedQueue).to(matcherExchange).with("matching.completed");
    }
    @Bean public Binding matcherV2FailureBinding(Queue matchingFailedQueue, DirectExchange matcherExchange) {
        return BindingBuilder.bind(matchingFailedQueue).to(matcherExchange).with("matching.failed");
    }

    @Bean
    public TopicExchange workflowExchange() {
        return new TopicExchange(QueueNames.EXCHANGE_WORKFLOW, true, false);
    }

    @Bean
    public DirectExchange dlxExchange() {
        return new DirectExchange(QueueNames.EXCHANGE_DLX, true, false);
    }

    private Map<String, Object> queueArgumentsWithDlx() {
        Map<String, Object> args = new HashMap<>();
        args.put("x-dead-letter-exchange", QueueNames.EXCHANGE_DLX);
        args.put("x-dead-letter-routing-key", RoutingKeys.RK_DLQ_WORKFLOW);
        return args;
    }

    // Queues
    @Bean
    public Queue cvParseRequestedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_CV_PARSE_REQUESTED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue cvParsedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_CV_PARSED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue cvParseFailedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_CV_PARSE_FAILED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue matchingRequestedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_MATCHING_REQUESTED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue matchingCompletedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_MATCHING_COMPLETED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue matchingFailedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_MATCHING_FAILED)
                .withArguments(queueArgumentsWithDlx())
                .build();
    }

    @Bean
    public Queue workflowCompletedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_WORKFLOW_COMPLETED)
                .build();
    }

    @Bean
    public Queue workflowFailedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_WORKFLOW_FAILED)
                .build();
    }

    @Bean
    public Queue accountDeletionRequestedQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_ACCOUNT_DELETION_REQUESTED)
                .build();
    }

    @Bean
    public Queue accountDeletionAckQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_ACCOUNT_DELETION_ACKNOWLEDGED)
                .build();
    }

    @Bean
    public Queue workflowDlqAlertQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_WORKFLOW_DLQ_ALERT)
                .build();
    }

    @Bean
    public Queue dlqWorkflowQueue() {
        return QueueBuilder.durable(QueueNames.QUEUE_DLQ_WORKFLOW)
                .build();
    }

    // Bindings to workflow-exchange
    @Bean
    public Binding bindCvParseRequested(Queue cvParseRequestedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(cvParseRequestedQueue).to(workflowExchange).with(RoutingKeys.RK_CV_PARSE_REQUESTED);
    }

    @Bean
    public Binding bindCvParsed(Queue cvParsedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(cvParsedQueue).to(workflowExchange).with(RoutingKeys.RK_CV_PARSED);
    }

    @Bean
    public Binding bindCvParseFailed(Queue cvParseFailedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(cvParseFailedQueue).to(workflowExchange).with(RoutingKeys.RK_CV_PARSE_FAILED);
    }

    @Bean
    public Binding bindMatchingRequested(Queue matchingRequestedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(matchingRequestedQueue).to(workflowExchange).with(RoutingKeys.RK_MATCHING_REQUESTED);
    }

    @Bean
    public Binding bindMatchingCompleted(Queue matchingCompletedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(matchingCompletedQueue).to(workflowExchange).with(RoutingKeys.RK_MATCHING_COMPLETED);
    }

    @Bean
    public Binding bindMatchingFailed(Queue matchingFailedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(matchingFailedQueue).to(workflowExchange).with(RoutingKeys.RK_MATCHING_FAILED);
    }

    @Bean
    public Binding bindWorkflowCompleted(Queue workflowCompletedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(workflowCompletedQueue).to(workflowExchange).with(RoutingKeys.RK_WORKFLOW_COMPLETED);
    }

    @Bean
    public Binding bindWorkflowFailed(Queue workflowFailedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(workflowFailedQueue).to(workflowExchange).with(RoutingKeys.RK_WORKFLOW_FAILED);
    }

    @Bean
    public Binding bindAccountDeletionRequested(Queue accountDeletionRequestedQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(accountDeletionRequestedQueue).to(workflowExchange).with(RoutingKeys.RK_ACCOUNT_DELETION_REQUESTED);
    }

    @Bean
    public Binding bindAccountDeletionAck(Queue accountDeletionAckQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(accountDeletionAckQueue).to(workflowExchange).with(RoutingKeys.RK_ACCOUNT_DELETION_ACK);
    }

    @Bean
    public Binding bindWorkflowDlqAlert(Queue workflowDlqAlertQueue, TopicExchange workflowExchange) {
        return BindingBuilder.bind(workflowDlqAlertQueue).to(workflowExchange).with(RoutingKeys.RK_WORKFLOW_DLQ_ALERT);
    }

    // Bindings to dlxExchange
    @Bean
    public Binding bindDlqWorkflow(Queue dlqWorkflowQueue, DirectExchange dlxExchange) {
        return BindingBuilder.bind(dlqWorkflowQueue).to(dlxExchange).with(RoutingKeys.RK_DLQ_WORKFLOW);
    }

    @Bean
    public MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    public RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(jsonMessageConverter());
        template.setMandatory(true);
        return template;
    }
}
