"""Structured application exceptions."""


class ContextFlowError(Exception):
    """Base exception for domain-level errors."""

    def __init__(self, message: str, status_code: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class FileValidationError(ContextFlowError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400, code="file_validation_error")


class ResourceNotFoundError(ContextFlowError):
    def __init__(self, message: str):
        super().__init__(message, status_code=404, code="not_found")


class OCREngineError(ContextFlowError):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message, status_code=status_code, code="ocr_engine_error")


class ProviderUnavailableError(ContextFlowError):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message, status_code=status_code, code="provider_unavailable")
