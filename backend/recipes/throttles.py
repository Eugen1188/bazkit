from django.conf import settings
from rest_framework.throttling import UserRateThrottle


class RecipeUserRateThrottle(UserRateThrottle):
    """Tageslimits gegen Spam. In Tests abschaltbar."""

    def allow_request(self, request, view):
        if not getattr(settings, "RECIPE_THROTTLES_ENABLED", True):
            return True
        return super().allow_request(request, view)


class RecipeCreateThrottle(RecipeUserRateThrottle):
    scope = "recipe_create"
    rate = "100/day"


class RecipeImageUploadThrottle(RecipeUserRateThrottle):
    scope = "recipe_image_upload"
    rate = "60/day"


class AvatarUploadThrottle(RecipeUserRateThrottle):
    scope = "avatar_upload"
    rate = "20/day"
