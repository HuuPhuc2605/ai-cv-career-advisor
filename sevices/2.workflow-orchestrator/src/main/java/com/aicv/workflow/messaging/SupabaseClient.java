package com.aicv.workflow.messaging;

import com.aicv.workflow.common.AppException;
import com.aicv.workflow.common.ErrorCode;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;

/** Server-only PostgREST client. Never logs credentials or provider response bodies. */
@Component
public class SupabaseClient {
    private final String baseUrl;
    private final String key;
    private final Duration timeout;
    private final HttpClient http;
    private final ObjectMapper mapper;

    @Autowired
    public SupabaseClient(@Value("${supabase.url}") String url,
                          @Value("${supabase.secret-key}") String key,
                          @Value("${supabase.timeout-ms:10000}") long timeoutMs) {
        this(url, key, timeoutMs, HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(timeoutMs)).build());
    }

    SupabaseClient(String url, String key, long timeoutMs, HttpClient http) {
        URI uri = URI.create(url);
        if (!"https".equals(uri.getScheme()) || uri.getHost() == null
                || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null
                || !(uri.getPath().isEmpty() || uri.getPath().equals("/"))) {
            throw new IllegalArgumentException("SUPABASE_URL must be an HTTPS origin");
        }
        if (key == null || !(key.startsWith("sb_secret_") || key.startsWith("eyJ"))) {
            throw new IllegalArgumentException("A Supabase backend secret/service-role key is required");
        }
        this.baseUrl = url.replaceAll("/+$", "");
        this.key = key;
        this.timeout = Duration.ofMillis(timeoutMs);
        this.http = http;
        this.mapper = new ObjectMapper().registerModule(new JavaTimeModule())
                .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
                .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    public static String eq(String value) {
        return "eq." + URLEncoder.encode(value, StandardCharsets.UTF_8).replace("+", "%20");
    }

    public HttpResponse<String> request(String method, String path, Object body) {
        try {
            HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(baseUrl + "/rest/v1/" + path))
                    .timeout(timeout).header("apikey", key).header("Content-Type", "application/json")
                    .header("Prefer", "return=representation,count=exact");
            // Modern sb_secret keys are opaque keys, not bearer JWTs.
            if (key.startsWith("eyJ")) request.header("Authorization", "Bearer " + key);
            request.method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)));
            HttpResponse<String> response = http.send(request.build(), HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() == 409) {
                throw AppException.conflict(ErrorCode.INVALID_STATE_TRANSITION, "Concurrent workflow change or duplicate record");
            }
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw unavailable();
            }
            return response;
        } catch (AppException e) {
            throw e;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw unavailable();
        } catch (Exception e) {
            throw unavailable();
        }
    }

    public <T> List<T> rows(String path, Class<T> type) {
        return decodeRows(request("GET", path, null).body(), type);
    }

    public <T> List<T> decodeRows(String json, Class<T> type) {
        try {
            return mapper.readValue(json, mapper.getTypeFactory().constructCollectionType(List.class, type));
        } catch (Exception e) { throw unavailable(); }
    }

    public <T> T rpc(String name, Map<String, Object> params, Class<T> type) {
        try {
            return mapper.readValue(request("POST", "rpc/" + name, params).body(), type);
        } catch (AppException e) { throw e; }
        catch (Exception e) { throw unavailable(); }
    }

    public Map<String, Object> fields(Object value) {
        Map<String, Object> fields = mapper.convertValue(value,
                new com.fasterxml.jackson.core.type.TypeReference<Map<String, Object>>() {});
        fields.remove("progress");
        if (fields.get("id") == null) fields.remove("id");
        return fields;
    }

    private AppException unavailable() {
        return new AppException(HttpStatus.SERVICE_UNAVAILABLE, ErrorCode.SYSTEM_ERROR,
                "Supabase data operation failed; check backend credentials and schema");
    }
}
