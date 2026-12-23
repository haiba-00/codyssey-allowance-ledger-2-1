class LedgerError(Exception):
    """사용자가 해결할 수 있는 오류."""

    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.hint = hint
