package com.aicv.workflow.service;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import java.time.Duration;
@Service @RequiredArgsConstructor
public class IdempotencyService {
 private final StringRedisTemplate redisTemplate;
 public boolean claim(String task,String step){return Boolean.TRUE.equals(redisTemplate.opsForValue().setIfAbsent("idemp:"+task+":"+step,"CLAIMED",Duration.ofMinutes(2)));}
 public void complete(String task,String step){redisTemplate.opsForValue().set("idemp:"+task+":"+step,"COMPLETED",Duration.ofHours(24));}
 public void release(String task,String step){redisTemplate.delete("idemp:"+task+":"+step);}
}
