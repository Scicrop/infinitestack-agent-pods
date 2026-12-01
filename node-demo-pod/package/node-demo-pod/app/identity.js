// Who is calling, from the X-IS-Identity header the IS signs on every request (POD_CONTRACT.md,
// section 7): a JWT HS256 with the key in IS_APP_IDENTITY_KEY, issuer "infinitestack", audience the
// plugin_id, valid 60 seconds. This is what the future @infinitestack/app SDK will ship.
import { createHmac, timingSafeEqual } from "node:crypto";

export const HEADER = "x-is-identity";
const ISSUER = "infinitestack";
const LEEWAY_SECONDS = 5;

export class IdentityError extends Error {}

const decodeJson = (segment) => {
  try {
    return JSON.parse(Buffer.from(segment, "base64url").toString("utf8"));
  } catch {
    throw new IdentityError("malformed token");
  }
};

export function verifyIdentity(token, keyBase64Url = process.env.IS_APP_IDENTITY_KEY || "",
                               appId = process.env.IS_PLUGIN_ID || "", now = Math.floor(Date.now() / 1000)) {
  if (!token) throw new IdentityError("missing X-IS-Identity");
  if (!keyBase64Url) throw new IdentityError("IS_APP_IDENTITY_KEY is not set");
  const parts = token.split(".");
  if (parts.length !== 3) throw new IdentityError("malformed token");
  const [headerB64, payloadB64, signatureB64] = parts;
  const header = decodeJson(headerB64);
  const claims = decodeJson(payloadB64);
  if (header.alg !== "HS256") throw new IdentityError("unexpected algorithm");
  const expected = createHmac("sha256", Buffer.from(keyBase64Url, "base64url"))
    .update(`${headerB64}.${payloadB64}`).digest();
  const signature = Buffer.from(signatureB64, "base64url");
  if (signature.length !== expected.length || !timingSafeEqual(signature, expected)) {
    throw new IdentityError("bad signature");
  }
  if (claims.iss !== ISSUER) throw new IdentityError("unexpected issuer");
  if (appId && claims.aud !== appId) throw new IdentityError("token issued for another app");
  if (typeof claims.exp !== "number" || now > claims.exp + LEEWAY_SECONDS) throw new IdentityError("token expired");
  return { user_id: claims.sub ?? null, username: claims.username ?? null, role: claims.role ?? null,
           principal_type: claims.principal_type ?? null };
}

/** Express middleware: req.identity, or a 401 through the error handler. */
export function requireUser(req, res, next) {
  try {
    req.identity = verifyIdentity(req.get(HEADER));
    next();
  } catch (e) {
    next(e);
  }
}
