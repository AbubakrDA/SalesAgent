import base64
import json


def make_token(tenant_id: str | None) -> str:
    """Build an unsigned JWT-shaped token with a tenant_id claim (stub-compatible)."""

    def enc(d: dict | str) -> str:
        raw = json.dumps(d) if isinstance(d, dict) else d
        if isinstance(raw, str):
            raw = raw.encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    header = enc({"alg": "HS256", "typ": "JWT"})
    payload = enc({"sub": "user-1", "tenant_id": tenant_id})
    signature = "stub-signature"  # This would be the actual signature in a real token
    return f"{header}.{payload}.{signature}"
