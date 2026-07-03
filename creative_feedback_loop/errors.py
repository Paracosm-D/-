class UserFacingError(Exception):
    """Error that should be shown without a traceback by default."""

    def __init__(self, message: str, cause: str, fix: str):
        super().__init__(message)
        self.message = message
        self.cause = cause
        self.fix = fix

    def render(self) -> str:
        return f"ERROR: {self.message}\nCause: {self.cause}\nFix: {self.fix}"
