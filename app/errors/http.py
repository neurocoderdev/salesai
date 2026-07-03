"""HTTP error hierarchy.

Mirrors `src/core/errors/`. Business code raises these instead of bare
exceptions; the global error handler maps them to the response envelope.

Each error carries a `status` and can `render()` a list of `{message, field}`
entries — matching the old envelope's `error` array shape.
"""

from typing import Any

from app.messages import ErrorMessages


class HttpError(Exception):
    status: int = 500

    def __init__(
        self,
        message: str | None = None,
        status: int | None = None,
        dev_error_code: int | None = None,
    ) -> None:
        self.message = message or self.__class__.__name__
        if status is not None:
            self.status = status
        self.dev_error_code = dev_error_code
        super().__init__(self.message)

    def render(self) -> list[dict[str, Any]]:
        return [{"message": self.message}]


class BadRequestError(HttpError):
    status = 400

    def __init__(self, message: str = ErrorMessages.BAD_REQUEST) -> None:
        super().__init__(message)


class UnauthenticatedError(HttpError):
    status = 401

    def __init__(self, message: str = ErrorMessages.UNAUTHENTICATED) -> None:
        super().__init__(message)


class UnauthorizedError(HttpError):
    status = 403

    def __init__(self, message: str = ErrorMessages.FORBIDDEN) -> None:
        super().__init__(message)


class NotFoundError(HttpError):
    status = 404

    def __init__(self, message: str = ErrorMessages.NOT_FOUND) -> None:
        super().__init__(message)


class MethodNotAllowedError(HttpError):
    status = 405

    def __init__(self, message: str = ErrorMessages.METHOD_NOT_ALLOWED) -> None:
        super().__init__(message)


class InternalServerError(HttpError):
    status = 500

    def __init__(self, message: str = ErrorMessages.INTERNAL) -> None:
        super().__init__(message)


class SchemaValidationError(HttpError):
    """Raised when DTO validation fails.

    Wraps a list of field-level errors so the envelope can surface the failing
    `field` path — matching the old `SchemaValidationError`.
    """

    status = 422

    def __init__(
        self, errors: list[dict[str, Any]], message: str = ErrorMessages.VALIDATION_FAILED
    ) -> None:
        self._errors = errors
        super().__init__(message)

    def render(self) -> list[dict[str, Any]]:
        return self._errors
