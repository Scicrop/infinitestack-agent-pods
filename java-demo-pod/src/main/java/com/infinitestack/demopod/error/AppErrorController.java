package com.infinitestack.demopod.error;

import java.util.Locale;
import java.util.Map;

import org.springframework.boot.web.servlet.error.ErrorController;
import org.springframework.context.MessageSource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServletRequest;

/**
 * Errors that never reach ApiErrorHandler (a template that fails while rendering, a filter, the
 * container) end up in /error. Answered with the same code and translated message, instead of
 * Spring's {"timestamp", "status", "error", "path"}. The cause was already logged by the
 * DispatcherServlet with its stack trace.
 */
@RestController
public class AppErrorController implements ErrorController {

    private final MessageSource messages;

    public AppErrorController(MessageSource messages) {
        this.messages = messages;
    }

    @RequestMapping("/error")
    public ResponseEntity<Map<String, String>> error(HttpServletRequest request, Locale locale) {
        Object code = request.getAttribute(RequestDispatcher.ERROR_STATUS_CODE);
        HttpStatus status = HttpStatus.resolve(code instanceof Integer i ? i : 500);
        if (status == null) {
            status = HttpStatus.INTERNAL_SERVER_ERROR;
        }
        String key = switch (status) {
            case NOT_FOUND -> "error.not-found";
            case UNAUTHORIZED -> "error.unauthorized";
            default -> "error.unexpected";
        };
        String errorCode = switch (status) {
            case NOT_FOUND -> "NOT_FOUND";
            case UNAUTHORIZED -> "UNAUTHORIZED";
            default -> "INTERNAL_ERROR";
        };
        return ResponseEntity.status(status).body(Map.of("code", errorCode, "message", messages.getMessage(key, null, locale)));
    }
}
