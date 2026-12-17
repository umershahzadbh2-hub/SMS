"""Marks the desktop app's replies, so the launcher can tell it apart from other
programs that may be using the same port."""

HEADER = "X-School-App"


class AppIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response[HEADER] = "1"
        return response
