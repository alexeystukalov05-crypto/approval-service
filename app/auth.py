"""
Auth stub for local development.

In production this would verify a JWT/session token against an auth service.
For local use, pass these headers:

    X-Auth-User: usr_123
    X-Auth-Permissions: approval:read,approval:create,approval:decide,approval:cancel

The workspace is taken from the URL path parameter — the auth layer must confirm
the user has access to that workspace.  For the stub we trust the caller.
"""
from fastapi import Header, HTTPException, status
from dataclasses import dataclass


PERMISSIONS = {
    "approval:read",
    "approval:create",
    "approval:decide",
    "approval:cancel",
}


@dataclass
class AuthContext:
    user_id: str
    permissions: set[str]


async def get_auth(
    x_auth_user: str = Header(..., alias="X-Auth-User", description="Authenticated user ID"),
    x_auth_permissions: str = Header(
        ...,
        alias="X-Auth-Permissions",
        description="Comma-separated list of permissions, e.g. approval:read,approval:create",
    ),
) -> AuthContext:
    if not x_auth_user.strip():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing user identity")

    perms = {p.strip() for p in x_auth_permissions.split(",") if p.strip()}
    unknown = perms - PERMISSIONS
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown permissions: {', '.join(unknown)}",
        )

    return AuthContext(user_id=x_auth_user.strip(), permissions=perms)


def require(ctx: AuthContext, permission: str) -> None:
    if permission not in ctx.permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission '{permission}' required",
        )
