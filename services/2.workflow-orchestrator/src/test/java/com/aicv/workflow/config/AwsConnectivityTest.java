package com.aicv.workflow.config;
import com.aicv.workflow.WorkflowApplication;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import static org.junit.jupiter.api.Assertions.*;
@EnabledIfEnvironmentVariable(named="WORKFLOW_LIVE_TESTS",matches="true")
@SpringBootTest(classes=WorkflowApplication.class,properties={
 "spring.rabbitmq.listener.simple.auto-startup=false","app.workflow.recovery-enabled=false",
 "app.workflow.outbox-enabled=false","spring.main.banner-mode=off"})
class AwsConnectivityTest {
 @Autowired RedisConnectionFactory redis;
 @Autowired ConnectionFactory rabbit;
 @Test void javaIamAuthenticatesAndPingsAws(){try(var c=redis.getConnection()){assertEquals("PONG",c.ping());}}
 @Test void javaConnectsToAmqps(){var c=rabbit.createConnection();try{assertTrue(c.isOpen());}finally{c.close();}}
}
