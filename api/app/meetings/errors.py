"""Meeting errors with no imports, so `app/errors.py` can map them without an import loop."""


class FirefliesError(Exception):
    """A failure with a short code that is safe to store and show. `retry`: worth trying again."""

    def __init__(self, code: str, *, retry: bool):
        super().__init__(code)
        self.code = code
        self.retry = retry
