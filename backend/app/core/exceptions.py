from typing import Optional, Dict


class AppError(Exception):
    """Base domain exception mapped to structured HTTP error responses at the API layer."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.headers = headers


class BadRequestError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=400)


class UnauthorizedError(AppError):
    def __init__(
        self,
        message: str = "Could not validate credentials.",
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=401,
            headers=headers or {"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access forbidden.") -> None:
        super().__init__(message=message, status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Requested resource not found.") -> None:
        super().__init__(message=message, status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict.") -> None:
        super().__init__(message=message, status_code=409)


class InternalServerError(AppError):
    def __init__(self, message: str = "Internal server error.") -> None:
        super().__init__(message=message, status_code=500)
