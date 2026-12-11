from django.db.models import Count
from rest_framework import generics
from rest_framework import status

from rest_framework.permissions import (
    IsAuthenticated
)

from rest_framework.response import Response

from rest_framework.views import APIView

from users.entitlements import lock_premium_nutrition
from rest_framework.parsers import FormParser, MultiPartParser


from .models import Recipe

from .serializers import (
    RecipeSerializer,
    RecipeSummarySerializer,
    GenerateRecipeSerializer
)

from .ai_service import (
    generate_recipe_with_ai,
    RecipeGenerationError
)
from .storage import (
    RecipeImageError,
    delete_recipe_image_if_unused,
    upload_recipe_image,
)
from .limits import (
    IMAGE_LIMIT_MESSAGE,
    RECIPE_LIMIT_MESSAGE,
    image_limit_reached,
    limit_response,
    recipe_limit_reached,
)
from .throttles import RecipeCreateThrottle, RecipeImageUploadThrottle
from .usage import (
    AIRecipeQuotaExceeded,
    get_ai_recipe_usage,
    refund_ai_recipe_generation,
    reserve_ai_recipe_generation,
)


class RecipeListCreateAPIView(
    generics.ListCreateAPIView
):

    serializer_class = RecipeSerializer

    permission_classes = [
        IsAuthenticated
    ]

    def summary_requested(self):
        return (
            self.request.method == "GET"
            and self.request.query_params.get("summary") in {"1", "true", "yes"}
        )

    def get_serializer_class(self):
        if self.summary_requested():
            return RecipeSummarySerializer
        return RecipeSerializer

    def get_queryset(self):
        queryset = (
            Recipe.objects
            .filter(
                user=self.request.user,
                is_community_snapshot=False,
            )
        )

        recipe_ids_param = self.request.query_params.get("ids")
        recipe_ids = []
        for value in (recipe_ids_param or "").split(","):
            try:
                recipe_id = int(value)
            except (TypeError, ValueError):
                continue
            if recipe_id > 0:
                recipe_ids.append(recipe_id)
        if recipe_ids_param is not None:
            queryset = queryset.filter(id__in=recipe_ids[:100])

        if self.summary_requested():
            queryset = queryset.annotate(ingredient_count=Count("ingredients"))
        else:
            queryset = queryset.prefetch_related("ingredients__product")

        return queryset.order_by("-created_at")

    def get_throttles(self):
        if self.request.method == "POST":
            return [RecipeCreateThrottle()]
        return super().get_throttles()

    def create(self, request, *args, **kwargs):
        if recipe_limit_reached(request.user):
            return limit_response(RECIPE_LIMIT_MESSAGE)
        return super().create(request, *args, **kwargs)


class RecipeDetailAPIView(
    generics.RetrieveUpdateDestroyAPIView
):

    serializer_class = RecipeSerializer

    permission_classes = [
        IsAuthenticated
    ]


    def get_queryset(self):

        return (
            Recipe.objects
            .filter(
                user=self.request.user
            )
            .prefetch_related(
                "ingredients__product"
            )
        )


    def perform_destroy(self, instance):

        image_key = instance.image_key
        super().perform_destroy(instance)
        delete_recipe_image_if_unused(image_key)


class RecipeImageAPIView(APIView):

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_throttles(self):
        if self.request.method == "POST":
            return [RecipeImageUploadThrottle()]
        return super().get_throttles()

    def get_recipe(self, request, pk):
        return Recipe.objects.filter(user=request.user, pk=pk).first()

    def post(self, request, pk):
        recipe = self.get_recipe(request, pk)
        if recipe is None:
            return Response({"detail": "Rezept nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)

        uploaded_file = request.FILES.get("image")
        if uploaded_file is None:
            return Response({"image": "Bitte wähle ein Bild aus."}, status=status.HTTP_400_BAD_REQUEST)
        if image_limit_reached(request.user, replacing=bool(recipe.image_key)):
            return limit_response(IMAGE_LIMIT_MESSAGE)

        try:
            new_key = upload_recipe_image(uploaded_file, request.user.id)
        except RecipeImageError as error:
            return Response({"image": str(error)}, status=status.HTTP_400_BAD_REQUEST)

        old_key = recipe.image_key
        recipe.image_key = new_key
        recipe.save(update_fields=["image_key", "updated_at"])
        if old_key and old_key != new_key:
            delete_recipe_image_if_unused(old_key)

        return Response(RecipeSerializer(recipe, context={"request": request}).data)

    def delete(self, request, pk):
        recipe = self.get_recipe(request, pk)
        if recipe is None:
            return Response({"detail": "Rezept nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)

        old_key = recipe.image_key
        if old_key:
            recipe.image_key = ""
            recipe.save(update_fields=["image_key", "updated_at"])
            delete_recipe_image_if_unused(old_key)
        return Response(status=status.HTTP_204_NO_CONTENT)


class GenerateRecipeAPIView(
    APIView
):

    permission_classes = [
        IsAuthenticated
    ]


    def post(
        self,
        request
    ):

        serializer = GenerateRecipeSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )


        try:
            reserve_ai_recipe_generation(request.user)
        except AIRecipeQuotaExceeded as error:
            return Response(
                {
                    "detail": "Dein KI-Kontingent für diesen Monat ist aufgebraucht.",
                    "code": "ai_recipe_quota_exceeded",
                    "ai_usage": error.usage,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )


        try:

            recipe = generate_recipe_with_ai(
                serializer.validated_data
            )

            recipe["ai_usage"] = get_ai_recipe_usage(request.user)
            if isinstance(recipe.get("nutrition"), dict):
                lock_premium_nutrition(recipe["nutrition"], request)

            return Response(
                recipe,
                status=status.HTTP_200_OK
            )


        except RecipeGenerationError as error:

            refund_ai_recipe_generation(request.user)

            return Response(
                {
                    "detail": str(error),
                    "code": error.code,
                    "ai_usage": get_ai_recipe_usage(request.user),
                },
                status=error.status_code,
            )

        except Exception:
            refund_ai_recipe_generation(request.user)
            raise


class AIRecipeUsageAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_ai_recipe_usage(request.user))
