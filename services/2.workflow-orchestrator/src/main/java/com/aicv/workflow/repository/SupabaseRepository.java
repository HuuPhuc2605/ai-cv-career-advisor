package com.aicv.workflow.repository;

import com.aicv.workflow.messaging.SupabaseClient;
import org.springframework.data.domain.*;
import java.util.*;

public abstract class SupabaseRepository<T> {
    protected final SupabaseClient client;
    protected final String table;
    protected final Class<T> type;
    protected SupabaseRepository(SupabaseClient client, String table, Class<T> type) {
        this.client = client; this.table = table; this.type = type;
    }
    protected List<T> list(String query) {
        // Page through PostgREST's server row cap; never silently truncate recovery/deletion.
        List<T> result = new ArrayList<>();
        for (int offset = 0; ; ) {
            List<T> batch = client.rows(table + "?select=*&" + query + "&limit=500&offset=" + offset, type);
            if (batch.isEmpty()) return result;
            result.addAll(batch); offset += batch.size();
        }
    }
    protected Page<T> page(String query, Pageable pageable) {
        int size = Math.min(pageable.getPageSize(), 100);
        long offset = (long) pageable.getPageNumber() * size;
        var response = client.request("GET", table + "?select=*&" + query
                + "&limit=" + size + "&offset=" + offset, null);
        String range = response.headers().firstValue("Content-Range").orElseThrow();
        long total = Long.parseLong(range.substring(range.lastIndexOf('/') + 1));
        return new PageImpl<>(client.decodeRows(response.body(), type),
                PageRequest.of(pageable.getPageNumber(), size), total);
    }
    protected long count(String query) {
        var response = client.request("GET", table + "?select=*&" + query + "&limit=0", null);
        String range = response.headers().firstValue("Content-Range").orElseThrow();
        return Long.parseLong(range.substring(range.lastIndexOf('/') + 1));
    }
    public T save(T value) {
        Map<String, Object> body = client.fields(value);
        Object id = body.get("id");
        String path = id == null ? table : table + "?id=" + SupabaseClient.eq(id.toString());
        var response = client.request(id == null ? "POST" : "PATCH", path, body);
        return client.decodeRows(response.body(), type).get(0);
    }
}
