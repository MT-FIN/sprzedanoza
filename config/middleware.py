from django.conf import settings


class NoIndexBeforeLaunchMiddleware:
    """Do startu publicznego (SITE_PUBLIC=0) każda odpowiedź ma X-Robots-Tag: noindex, nofollow."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not settings.SITE_PUBLIC:
            response["X-Robots-Tag"] = "noindex, nofollow"
        return response
