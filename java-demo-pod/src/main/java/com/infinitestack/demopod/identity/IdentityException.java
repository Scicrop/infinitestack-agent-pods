package com.infinitestack.demopod.identity;

/** The request carries no valid X-IS-Identity. */
public class IdentityException extends RuntimeException {

    public IdentityException(String message) {
        super(message);
    }
}
