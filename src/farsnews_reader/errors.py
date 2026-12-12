from __future__ import annotations

from .models import ErrorCode, ToolError


class FarsNewsError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str,
        source_url: str | None = None,
        details: dict | None = None,
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.source_url = source_url
        self.details = details
        self.status_code = status_code

    def to_model(self) -> ToolError:
        return ToolError(
            code=self.code,
            message=self.message,
            source_url=self.source_url,
            details=self.details,
        )
