"""Shared public errors; importing this module never loads a model."""


class SourceSearchError(Exception):
    def __init__(self, code, message, retryable=False):
        super().__init__(message)
        self.code = code
        self.message = str(message)
        self.retryable = bool(retryable)

    def to_dict(self):
        return {"schema_version": "1.0", "status": "error", "error": {
            "code": self.code, "message": self.message, "retryable": self.retryable}}
