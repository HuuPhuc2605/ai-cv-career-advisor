package com.aicv.workflow.security;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.annotation.PostConstruct;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;

@Slf4j
@Component
public class JwtTokenProvider {

    @Value("${jwt.secret}")
    private String jwtSecret;

    private SecretKey key;

    @PostConstruct
    public void init() {
        if (jwtSecret == null || jwtSecret.trim().length() < 32) {
            throw new IllegalArgumentException("JWT_SECRET must be at least 32 characters long");
        }
        this.key = Keys.hmacShaKeyFor(jwtSecret.getBytes(StandardCharsets.UTF_8));
    }

    public UserPrincipal validateAndExtract(String token) {
        try {
            Claims claims = Jwts.parser()
                    .verifyWith(key)
                    .build()
                    .parseSignedClaims(token)
                    .getPayload();

            String tokenType = claims.get("tokenType", String.class);
            if (!"access".equals(tokenType)) {
                log.warn("Invalid token type in JWT: {}", tokenType);
                return null;
            }

            String userId = claims.getSubject();
            if (userId == null || userId.trim().isEmpty()) {
                log.warn("JWT sub (userId) is missing or empty");
                return null;
            }

            String email = claims.get("email", String.class);
            String role = claims.get("role", String.class);

            return UserPrincipal.create(userId, email, role);
        } catch (JwtException | IllegalArgumentException e) {
            log.warn("JWT verification failed: {}", e.getMessage());
            return null;
        }
    }
}
