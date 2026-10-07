package com.aicv.workflow.common;

import lombok.Getter;
import org.springframework.http.HttpStatus;

@Getter
public class AppException extends RuntimeException {

    private final HttpStatus status;
    private final ErrorCode errorCode;

    public AppException(HttpStatus status, ErrorCode errorCode, String message) {
        super(message);
        this.status = status;
        this.errorCode = errorCode;
    }

    public static AppException badRequest(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.BAD_REQUEST, errorCode, message);
    }

    public static AppException unauthorized(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.UNAUTHORIZED, errorCode, message);
    }

    public static AppException forbidden(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.FORBIDDEN, errorCode, message);
    }

    public static AppException notFound(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.NOT_FOUND, errorCode, message);
    }

    public static AppException conflict(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.CONFLICT, errorCode, message);
    }

    public static AppException internal(ErrorCode errorCode, String message) {
        return new AppException(HttpStatus.INTERNAL_SERVER_ERROR, errorCode, message);
    }
}
