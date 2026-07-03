"""Application-wide constants.

Mirrors the old `src/constant.ts`. Do not hardcode these values elsewhere.
"""

# Pagination
PAGINATION_LIMIT = 15
PAGINATION_MAX_LIMIT = 50

# Authorization scopes (highest privilege first).
# Two-role model: admin (super-admin, sees everything) > user (own account only).
SCOPES = ("admin", "user")
SCOPE_ADMIN = "admin"
SCOPE_USER = "user"
