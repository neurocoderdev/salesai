"""Central message catalog.

Single source of truth for user-facing response messages — the lightweight
equivalent of the old i18n translation file, without the multi-language runtime.
Edit strings here rather than scattering literals across controllers/errors.

Two groups:
  - `Messages`      : CRUD/success templates, formatted with a `module` label.
  - `ErrorMessages` : default messages for the HttpError hierarchy.

Success templates use `{module}` (and sometimes `{action}`) placeholders; call
`.format(module=...)` — helpers `Messages.for_module(...)` are provided.
"""


class Messages:
    # --- CRUD / success (parametrized by {module}) ---
    LIST = "{module} list fetched successfully"
    CATALOGUE = "{module} catalogue fetched successfully"
    CREATED = "{module} created successfully"
    FETCHED = "{module} fetched successfully"
    UPDATED = "{module} updated successfully"
    DELETED = "{module} deleted successfully"
    DESTROYED = "{module} permanently deleted"
    RESTORED = "{module} restored successfully"
    # custom endpoints, e.g. status change -> "Product activated"
    STATUS = "{module} {action}"

    # --- Auth ---
    REGISTERED = "Account registered successfully"
    LOGIN_SUCCESS = "Login successful"

    # --- System ---
    HEALTHY = "Service healthy"
    READY = "Service ready"

    @staticmethod
    def format(template: str, **kwargs: str) -> str:
        return template.format(**kwargs)


class ErrorMessages:
    BAD_REQUEST = "Bad request"
    UNAUTHENTICATED = "Unauthenticated"
    INVALID_TOKEN = "Invalid or expired token"
    ACCOUNT_INACTIVE = "Account not found or inactive"
    FORBIDDEN = "You do not have permission to perform this action"
    ADMIN_REQUIRED = "Admin privilege required"
    NOT_FOUND = "Resource not found"
    METHOD_NOT_ALLOWED = "Method not allowed"
    INTERNAL = "Internal server error"
    VALIDATION_FAILED = "Validation failed"

    # --- Auth-specific ---
    EMAIL_EXISTS = "An account with this email already exists"
    INVALID_CREDENTIALS = "Invalid email or password"
    ACCOUNT_DISABLED = "Account is inactive"
    SERVICE_UNAVAILABLE = "Service unavailable"
