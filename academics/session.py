from django.contrib.auth import logout


class AccountSessionMiddleware:
    """A version change ends old sessions even after an account is reactivated."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/") and request.user.is_authenticated:
            profile = getattr(request.user, "profile", None)
            if profile and request.session.get("account_version", 0) != profile.session_version:
                logout(request)
        return self.get_response(request)
