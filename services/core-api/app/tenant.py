import re
from fastapi import Header, HTTPException, status

# Allow only clean slug/UUID-like tenant identifiers (prevents path/header injection)
TENANT_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")


def get_verified_tenant_id(
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_actor_role: str = Header(default="staff", alias="X-Actor-Role"),
) -> str:
    """
    Validates and normalizes tenant context per request.
    In production, derive tenant_id from a verified JWT/OIDC claim and assert
    that any requested tenant matches the authenticated principal's scope.
    """
    if not x_tenant_id or not TENANT_ID_PATTERN.match(x_tenant_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing or invalid X-Tenant-ID header.",
        )

    if x_actor_role not in {"admin", "staff", "teacher", "system"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized actor role.",
        )

    return x_tenant_id.lower()