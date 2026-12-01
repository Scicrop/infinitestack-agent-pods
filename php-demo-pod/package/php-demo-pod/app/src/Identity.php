<?php
declare(strict_types=1);

namespace DemoPod;

/**
 * Who is calling, from the X-IS-Identity header the IS signs on every request (POD_CONTRACT.md,
 * section 7): a JWT HS256 with the key in IS_APP_IDENTITY_KEY, issuer "infinitestack", audience
 * the plugin_id, valid 60 s. This is what the future infinitestack/app SDK will ship; until then
 * a pod carries it.
 */
final class Identity
{
    public const HEADER = 'X-IS-Identity';
    public const ISSUER = 'infinitestack';
    private const LEEWAY_SECONDS = 5;

    private function __construct(
        public readonly ?string $userId,
        public readonly ?string $username,
        public readonly ?string $role,
        public readonly ?string $principalType,
    ) {
    }

    /** The caller of the current request, or IdentityError. */
    public static function fromRequest(): self
    {
        $token = $_SERVER['HTTP_X_IS_IDENTITY'] ?? '';
        return self::verify($token, (string) getenv('IS_APP_IDENTITY_KEY'), (string) getenv('IS_PLUGIN_ID'));
    }

    public static function verify(string $token, string $keyBase64Url, string $appId, ?int $now = null): self
    {
        if ($token === '') {
            throw new IdentityError('missing ' . self::HEADER);
        }
        if ($keyBase64Url === '') {
            throw new IdentityError('IS_APP_IDENTITY_KEY is not set');
        }
        $parts = explode('.', $token);
        if (count($parts) !== 3) {
            throw new IdentityError('malformed token');
        }
        [$headerB64, $payloadB64, $signatureB64] = $parts;
        $header = json_decode(self::base64UrlDecode($headerB64), true);
        $claims = json_decode(self::base64UrlDecode($payloadB64), true);
        if (!is_array($header) || !is_array($claims)) {
            throw new IdentityError('malformed token');
        }
        if (($header['alg'] ?? null) !== 'HS256') {
            throw new IdentityError('unexpected algorithm');
        }
        $expected = hash_hmac('sha256', $headerB64 . '.' . $payloadB64, self::base64UrlDecode($keyBase64Url), true);
        if (!hash_equals($expected, self::base64UrlDecode($signatureB64))) {
            throw new IdentityError('bad signature');
        }
        if (($claims['iss'] ?? null) !== self::ISSUER) {
            throw new IdentityError('unexpected issuer');
        }
        if ($appId !== '' && ($claims['aud'] ?? null) !== $appId) {
            throw new IdentityError('token issued for another app');
        }
        $expires = $claims['exp'] ?? null;
        if ((!is_int($expires) && !is_float($expires)) || ($now ?? time()) > $expires + self::LEEWAY_SECONDS) {
            throw new IdentityError('token expired');
        }
        return new self($claims['sub'] ?? null, $claims['username'] ?? null, $claims['role'] ?? null,
            $claims['principal_type'] ?? null);
    }

    private static function base64UrlDecode(string $segment): string
    {
        $decoded = base64_decode(strtr($segment, '-_', '+/') . str_repeat('=', (4 - strlen($segment) % 4) % 4), true);
        return $decoded === false ? '' : $decoded;
    }
}
