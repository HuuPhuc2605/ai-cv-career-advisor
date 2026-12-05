package com.aicv.workflow.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.serializer.GenericJackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class RedisConfig {

    @Bean
    public org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory redisConnectionFactory(
            org.springframework.boot.autoconfigure.data.redis.RedisProperties properties,
            @org.springframework.beans.factory.annotation.Value("${redis-iam.enabled}") boolean iam,
            @org.springframework.beans.factory.annotation.Value("${redis-iam.cache-name}") String cache,
            @org.springframework.beans.factory.annotation.Value("${redis-iam.region}") String region,
            @org.springframework.beans.factory.annotation.Value("${redis-iam.profile:}") String profile) {
        var server = new org.springframework.data.redis.connection.RedisStandaloneConfiguration(properties.getHost(), properties.getPort());
        server.setUsername(properties.getUsername());
        var builder = org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration.builder()
                .commandTimeout(java.time.Duration.ofSeconds(10));
        if (properties.getSsl().isEnabled()) builder.useSsl();
        if (iam) {
            if (!properties.getSsl().isEnabled()) throw new IllegalArgumentException("Redis IAM requires TLS");
            software.amazon.awssdk.auth.credentials.AwsCredentialsProvider credentials = profile.isBlank()
                    ? software.amazon.awssdk.auth.credentials.DefaultCredentialsProvider.create()
                    : software.amazon.awssdk.auth.credentials.ProfileCredentialsProvider.create(profile);
            var tokens = new RedisIamTokenProvider(credentials, cache, properties.getUsername(), region);
            builder.redisCredentialsProviderFactory(new org.springframework.data.redis.connection.lettuce.RedisCredentialsProviderFactory() {
                @Override public io.lettuce.core.RedisCredentialsProvider createCredentialsProvider(
                        org.springframework.data.redis.connection.RedisConfiguration configuration) {
                    return () -> reactor.core.publisher.Mono.fromSupplier(() ->
                            io.lettuce.core.RedisCredentials.just(properties.getUsername(), tokens.token()));
                }
            });
        } else if (properties.getPassword() != null) server.setPassword(properties.getPassword());
        return new org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory(server, builder.build());
    }

    @Bean
    public StringRedisTemplate stringRedisTemplate(RedisConnectionFactory connectionFactory) {
        return new StringRedisTemplate(connectionFactory);
    }

    @Bean
    public RedisTemplate<String, Object> redisTemplate(RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, Object> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(new GenericJackson2JsonRedisSerializer());
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setHashValueSerializer(new GenericJackson2JsonRedisSerializer());
        return template;
    }
}
