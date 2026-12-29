"""Domain errors raised by the pure business rules and mapped to HTTP by ``app.errors``."""


class RuleError(Exception):
    """A business rule refused the change. ``status`` is 409 for state conflicts, else 422."""

    def __init__(self, code: str, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
