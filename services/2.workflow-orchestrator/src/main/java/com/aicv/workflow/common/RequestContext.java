package com.aicv.workflow.common;

import java.util.UUID;

/** Request-scoped correlation id shared by response metadata and headers. */
public final class RequestContext {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    private RequestContext() {}

    public static String getOrCreate() {
        String current = REQUEST_ID.get();
        if (current == null) {
            current = UUID.randomUUID().toString();
            REQUEST_ID.set(current);
        }
        return current;
    }

    public static void set(String requestId) {
        REQUEST_ID.set(requestId);
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
