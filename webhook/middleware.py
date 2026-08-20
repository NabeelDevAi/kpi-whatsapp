from django.conf import settings
from django.http import JsonResponse


class WebhookIPWhitelistMiddleware:
    """Restrict /api/webhook/ to whitelisted IPs (SRS §3.3).

    ALLOWED_WEBHOOK_IPS empty -> allow all (development mode).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/webhook/"):
            allowed = settings.ALLOWED_WEBHOOK_IPS
            if allowed:
                client_ip = self._client_ip(request)
                if client_ip not in allowed:
                    return JsonResponse({"error": "Forbidden"}, status=403)
        return self.get_response(request)

    @staticmethod
    def _client_ip(request):
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR", "")
