package com.infinitestack.demopod.controller;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.infinitestack.demopod.identity.Identity;
import com.infinitestack.demopod.identity.IdentityVerifier;

import jakarta.servlet.http.HttpServletRequest;

/** The API of the app: the health check the IS waits for, and who is calling. */
@RestController
@RequestMapping("${infinitestack.plugin.base-path}/api")
public class PluginRuntimeController {

    private final IdentityVerifier identityVerifier;

    public PluginRuntimeController(IdentityVerifier identityVerifier) {
        this.identityVerifier = identityVerifier;
    }

    /** What the IS calls before it sends traffic to a JVM or native app. */
    @GetMapping("/runtime-health")
    public String runtimeHealth() {
        return "ok";
    }

    /** The caller, from X-IS-Identity; 401 in the person's language otherwise (ApiErrorHandler). */
    @GetMapping("/me")
    public Identity me(HttpServletRequest request) {
        return identityVerifier.fromRequest(request);
    }
}
