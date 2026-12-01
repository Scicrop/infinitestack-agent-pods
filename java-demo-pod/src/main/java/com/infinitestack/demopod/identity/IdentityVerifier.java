package com.infinitestack.demopod.identity;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Map;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import jakarta.servlet.http.HttpServletRequest;

/**
 * Checks the X-IS-Identity header the IS signs on every request (POD_CONTRACT.md, section 7): a JWT
 * HS256 with the key in IS_APP_IDENTITY_KEY, issuer "infinitestack", audience the plugin_id, valid
 * 60 seconds. Trust it, not X-IS-User-Id / X-IS-Role, which are not signed.
 */
@Component
public class IdentityVerifier {

    public static final String HEADER = "X-IS-Identity";
    static final String ISSUER = "infinitestack";
    static final long LEEWAY_SECONDS = 5;

    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {
    };

    private final ObjectMapper json;
    private final byte[] key;
    private final String appId;

    public IdentityVerifier(ObjectMapper json, @Value("${infinitestack.app.identity-key}") String keyBase64Url,
                            @Value("${infinitestack.plugin.id}") String appId) {
        this.json = json;
        this.key = keyBase64Url == null || keyBase64Url.isBlank() ? new byte[0] : Base64.getUrlDecoder().decode(keyBase64Url);
        this.appId = appId;
    }

    public Identity fromRequest(HttpServletRequest request) {
        return verify(request.getHeader(HEADER), System.currentTimeMillis() / 1000);
    }

    Identity verify(String token, long now) {
        if (token == null || token.isBlank()) {
            throw new IdentityException("missing " + HEADER);
        }
        if (key.length == 0) {
            throw new IdentityException("IS_APP_IDENTITY_KEY is not set");
        }
        String[] parts = token.split("\\.");
        if (parts.length != 3) {
            throw new IdentityException("malformed token");
        }
        Map<String, Object> header = decode(parts[0]);
        Map<String, Object> claims = decode(parts[1]);
        if (!"HS256".equals(header.get("alg"))) {
            throw new IdentityException("unexpected algorithm");
        }
        if (!MessageDigest.isEqual(sign(parts[0] + "." + parts[1]), base64Url(parts[2]))) {
            throw new IdentityException("bad signature");
        }
        if (!ISSUER.equals(claims.get("iss"))) {
            throw new IdentityException("unexpected issuer");
        }
        if (appId != null && !appId.isBlank() && !appId.equals(claims.get("aud"))) {
            throw new IdentityException("token issued for another app");
        }
        if (!(claims.get("exp") instanceof Number exp) || now > exp.longValue() + LEEWAY_SECONDS) {
            throw new IdentityException("token expired");
        }
        return new Identity(text(claims.get("sub")), text(claims.get("username")), text(claims.get("role")),
                text(claims.get("principal_type")));
    }

    private byte[] sign(String signingInput) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return mac.doFinal(signingInput.getBytes(StandardCharsets.US_ASCII));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HmacSHA256 is not available", e);
        }
    }

    private Map<String, Object> decode(String segment) {
        try {
            return json.readValue(base64Url(segment), MAP);
        } catch (Exception e) {
            throw new IdentityException("malformed token");
        }
    }

    private static byte[] base64Url(String segment) {
        try {
            return Base64.getUrlDecoder().decode(segment);
        } catch (IllegalArgumentException e) {
            throw new IdentityException("malformed token");
        }
    }

    private static String text(Object value) {
        return value == null ? null : value.toString();
    }
}
