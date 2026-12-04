from fastapi import status

from app.core.exceptions import AtharError


class AINotConfiguredError(AtharError):
    def __init__(
        self,
        message_ar: str = "خدمة مساعد أثَر الذكي غير مفعّلة أو لم يُضبط مفتاح المزود بعد.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="AI_NOT_CONFIGURED",
            message_ar=message_ar,
        )


class AIConsentRequiredError(AtharError):
    def __init__(
        self,
        message_ar: str = "يجب الموافقة الصريحة قبل تضمين بيانات خطتك أو ملفك الأكاديمي في طلب الذكاء الاصطناعي، أو استخدام الوضع العام.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CONSENT_REQUIRED",
            message_ar=message_ar,
        )


class AIRateLimitError(AtharError):
    def __init__(
        self,
        message_ar: str = "تم تجاوز الحد المسموح به من طلبات المساعد الذكي. يرجى المحاولة لاحقًا.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="AI_RATE_LIMITED",
            message_ar=message_ar,
        )


class AIProviderTimeoutError(AtharError):
    def __init__(
        self,
        message_ar: str = "انتهت مهلة الاتصال بمزود الذكاء الاصطناعي. يرجى إعادة المحاولة.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="AI_PROVIDER_TIMEOUT",
            message_ar=message_ar,
        )


class AIInvalidResponseError(AtharError):
    def __init__(
        self,
        message_ar: str = "أعاد مزود الذكاء الاصطناعي استجابة غير صالحة أو فارغة.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="AI_INVALID_RESPONSE",
            message_ar=message_ar,
        )


class AIProviderError(AtharError):
    def __init__(
        self,
        message_ar: str = "تعذر إتمام الطلب لدى مزود الذكاء الاصطناعي حاليًا.",
    ) -> None:
        super().__init__(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="AI_PROVIDER_ERROR",
            message_ar=message_ar,
        )
