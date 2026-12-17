"""Domain exceptions mapped to HTTP responses by the API layer."""


class RequestConflictError(Exception):
    """Same idempotency key reused with a different payload."""


class QuotaExceededError(Exception):
    """User/tenant quota or queue capacity exceeded."""
