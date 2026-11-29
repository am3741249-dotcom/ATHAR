from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class AtharError(HTTPException):
    def __init__(
        self,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str,
        message_ar: str,
        details: dict | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            detail={"code": code, "message_ar": message_ar, "details": details or {}},
        )


async def athar_http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "code" in exc.detail and "message_ar" in exc.detail:
        payload = {
            "error": {
                "code": exc.detail["code"],
                "message_ar": exc.detail["message_ar"],
                "details": exc.detail.get("details", {}),
            }
        }
    else:
        payload = {
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message_ar": str(exc.detail) if exc.detail else "حدث خطأ غير متوقع.",
                "details": {},
            }
        }
    return JSONResponse(status_code=exc.status_code, content=payload)
