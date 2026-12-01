package com.infinitestack.demopod.identity;

import com.fasterxml.jackson.annotation.JsonProperty;

/** Who is calling, as the IS authenticated them. Serialized in snake_case, as the other pods. */
public record Identity(@JsonProperty("user_id") String userId, String username, String role,
                       @JsonProperty("principal_type") String principalType) {
}
