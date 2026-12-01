package com.infinitestack.demopod.error;

import java.util.Locale;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import com.infinitestack.demopod.identity.IdentityException;

import jakarta.servlet.http.HttpServletRequest;

/**
 * Every error the person can see (POD_CONTRACT.md, section 12): logged to stdout with context, the
 * exception type and its cause; answered with a stable code and a message in the person's language.
 * Nothing internal (stack trace, exception message) reaches the browser.
 */
@RestControllerAdvice
public class ApiErrorHandler {

    private static final Logger log = LoggerFactory.getLogger(ApiErrorHandler.class);

    private final MessageSource messages;

    public ApiErrorHandler(MessageSource messages) {
        this.messages = messages;
    }

    @ExceptionHandler(IdentityException.class)
    public ResponseEntity<Map<String, String>> unauthorized(IdentityException e, HttpServletRequest request, Locale locale) {
        log.warn("Request without a valid X-IS-Identity | path: {} | error: {}", request.getRequestURI(), e.getMessage());
        return answer(HttpStatus.UNAUTHORIZED, "UNAUTHORIZED", "error.unauthorized", locale);
    }

    @ExceptionHandler(NoResourceFoundException.class)
    public ResponseEntity<Map<String, String>> notFound(NoResourceFoundException e, Locale locale) {
        return answer(HttpStatus.NOT_FOUND, "NOT_FOUND", "error.not-found", locale);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, String>> unexpected(Exception e, HttpServletRequest request, Locale locale) {
        // The logger prints the type, the message, the cause chain and the stack trace.
        log.error("Unhandled error | method: {} | path: {}", request.getMethod(), request.getRequestURI(), e);
        return answer(HttpStatus.INTERNAL_SERVER_ERROR, "INTERNAL_ERROR", "error.unexpected", locale);
    }

    private ResponseEntity<Map<String, String>> answer(HttpStatus status, String code, String key, Locale locale) {
        return ResponseEntity.status(status).body(Map.of("code", code, "message", messages.getMessage(key, null, locale)));
    }
}
