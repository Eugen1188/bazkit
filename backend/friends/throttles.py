from django.conf import settings
from rest_framework.throttling import UserRateThrottle


class FriendRequestThrottle(UserRateThrottle):
    scope = "friend_requests"
    rate = "30/hour"

    def allow_request(self, request, view):
        if not getattr(settings, "FRIEND_THROTTLES_ENABLED", True):
            return True
        return super().allow_request(request, view)
