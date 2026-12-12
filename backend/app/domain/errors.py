"""Domain errors mapped to HTTP in a single handler."""


class DomainError(Exception):
    """Base class for all business errors carried with a stable code + Spanish message."""

    code = "DOMAIN_ERROR"
    status_code = 500

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class NotFound(DomainError):
    code = "NOT_FOUND"
    status_code = 404


class ValidationError(DomainError):
    code = "VALIDATION_ERROR"
    status_code = 422
