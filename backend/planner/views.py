from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from lists.models import SavedList, SavedListItem
from lists.primary import get_primary_list
from lists.views import touch_saved_list
from lists.serializers import PrimaryListSerializer
from products.pricing import scaled_price
from recipes.models import Recipe

from users.entitlements import (
    current_week_bounds,
    premium_required_response,
    request_has_premium,
)

from .ai_service import plan_recipe_slots_automatically, plan_recipe_slots_with_ai
from .models import WeeklyPlanEntry
from .serializers import WeeklyPlanEntrySerializer, WeeklyPlanGenerateSerializer


PRICE_SNAPSHOT_FIELDS = (
    "price_source",
    "price_currency",
    "price_date",
    "price_store",
    "price_sample_count",
    "package_price",
    "package_quantity",
    "package_unit",
)
MEAL_TYPES = ("breakfast", "lunch", "dinner")


def current_week_start():
    return current_week_bounds()[0]


def request_range(request, default_days=7):
    start_value = request.query_params.get("start") or request.data.get("start")
    end_value = request.query_params.get("end") or request.data.get("end")
    start = parse_date(str(start_value)) if start_value else current_week_start()
    end = parse_date(str(end_value)) if end_value else start + timedelta(days=default_days - 1)

    if start is None or end is None:
        raise ValueError("Start und Ende müssen gültige Datumswerte im Format JJJJ-MM-TT sein.")
    if end < start:
        raise ValueError("Das Enddatum darf nicht vor dem Startdatum liegen.")
    if (end - start).days > 31:
        raise ValueError("Es können höchstens 32 Tage gleichzeitig geladen werden.")
    return start, end


PLANNER_LOCK_MESSAGE = (
    "Die aktuelle Woche planst du kostenlos. "
    "Weitere Wochen sind in Premium enthalten."
)


def is_free_planner_range(start, end):
    """Basis-Konten dürfen nur die aktuelle Woche (Mo–So) nutzen."""
    week_start, week_end = current_week_bounds()
    return week_start <= start and end <= week_end


def planner_locked(request, start, end=None):
    """Prüft, ob der Zeitraum für dieses Konto gesperrt ist.

    Premium darf jede Woche planen, Basis nur die aktuelle Woche.
    Löschen bleibt immer erlaubt, damit frühere Premium-Nutzer ihre Daten
    aufräumen können.
    """
    if request_has_premium(request):
        return False
    return not is_free_planner_range(start, end or start)


def planner_locked_response():
    return premium_required_response("planner", PLANNER_LOCK_MESSAGE)


def entries_for_range(user, start, end, include_products=False):
    queryset = (
        WeeklyPlanEntry.objects
        .filter(user=user, date__range=(start, end))
        .select_related("recipe")
        .order_by("date", "meal_type")
    )
    if include_products:
        return queryset.prefetch_related("recipe__ingredients__product")
    return queryset.prefetch_related("recipe__ingredients")


def serialize_entries(entries, request):
    return WeeklyPlanEntrySerializer(
        entries,
        many=True,
        context={"request": request},
    ).data


class WeeklyPlanEntryListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            start, end = request_range(request)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if planner_locked(request, start, end):
            return planner_locked_response()

        entries = entries_for_range(request.user, start, end)
        return Response(serialize_entries(entries, request))

    @transaction.atomic
    def post(self, request):
        serializer = WeeklyPlanEntrySerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if planner_locked(request, values["date"]):
            return planner_locked_response()
        entry = WeeklyPlanEntry.objects.create(
            user=request.user,
            date=values["date"],
            meal_type=values["meal_type"],
            recipe=values["recipe"],
            servings=values.get("servings") or max(values["recipe"].servings, 1),
        )
        entry = (
            WeeklyPlanEntry.objects
            .select_related("recipe")
            .prefetch_related("recipe__ingredients")
            .get(pk=entry.pk)
        )
        return Response(
            WeeklyPlanEntrySerializer(entry, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WeeklyPlanEntryDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk):
        return (
            WeeklyPlanEntry.objects
            .filter(pk=pk, user=request.user)
            .select_related("recipe")
            .prefetch_related("recipe__ingredients")
            .first()
        )

    def patch(self, request, pk):
        entry = self.get_object(request, pk)
        if entry is None:
            return Response(
                {"detail": "Der geplante Eintrag wurde nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = WeeklyPlanEntrySerializer(
            entry,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        new_date = serializer.validated_data.get("date", entry.date)
        if planner_locked(request, entry.date) or planner_locked(request, new_date):
            return planner_locked_response()
        serializer.save(user=request.user)
        return Response(serializer.data)

    def delete(self, request, pk):
        entry = self.get_object(request, pk)
        if entry is None:
            return Response(
                {"detail": "Der geplante Eintrag wurde nicht gefunden."},
                status=status.HTTP_404_NOT_FOUND,
            )
        entry.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WeeklyPlanGenerateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        if not request_has_premium(request):
            return premium_required_response(
                "planner_generate",
                "Der automatische Wochenplan ist in Premium enthalten.",
            )
        options = WeeklyPlanGenerateSerializer(data=request.data)
        options.is_valid(raise_exception=True)
        preferences = options.validated_data
        try:
            start, end = request_range(request)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

        if (end - start).days != 6:
            return Response(
                {"detail": "Die automatische Planung benötigt genau sieben Tage."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        recipes = list(
            Recipe.objects
            .filter(
                user=request.user,
                is_community_snapshot=False,
                calories__isnull=False,
                protein__isnull=False,
                carbohydrates__isnull=False,
                fat__isnull=False,
                fiber__isnull=False,
            )
            .prefetch_related("ingredients")
            .order_by("category", "name", "id")
            [:120]
        )
        if not recipes:
            return Response(
                {
                    "detail": (
                        "Für die automatische Planung brauchst du mindestens ein eigenes Rezept "
                        "mit vollständig berechneten Nährwerten."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        overwrite = preferences["overwrite"]
        meal_types = preferences["meal_types"]
        occupied_slots = {
            (entry.date, entry.meal_type)
            for entry in WeeklyPlanEntry.objects.filter(
                user=request.user,
                date__range=(start, end),
            )
        }
        slots_to_plan = []
        day = start
        while day <= end:
            for meal_type in meal_types:
                if (day, meal_type) not in occupied_slots or overwrite:
                    slots_to_plan.append((day, meal_type))
            day += timedelta(days=1)

        ai_assignments = plan_recipe_slots_with_ai(recipes, slots_to_plan, preferences)
        assignments = ai_assignments or plan_recipe_slots_automatically(
            recipes,
            slots_to_plan,
            preferences,
        )
        recipes_by_id = {recipe.id: recipe for recipe in recipes}
        changed = 0
        day = start
        while day <= end:
            for meal_type in meal_types:
                has_entries = (day, meal_type) in occupied_slots
                if has_entries and not overwrite:
                    continue
                recipe = recipes_by_id[assignments[(day.isoformat(), meal_type)]]
                if overwrite:
                    WeeklyPlanEntry.objects.filter(
                        user=request.user,
                        date=day,
                        meal_type=meal_type,
                    ).delete()
                WeeklyPlanEntry.objects.create(
                    user=request.user,
                    date=day,
                    meal_type=meal_type,
                    recipe=recipe,
                    servings=preferences["servings"],
                )
                changed += 1
            day += timedelta(days=1)

        entries = entries_for_range(request.user, start, end)
        return Response({
            "entries": serialize_entries(entries, request),
            "changed_count": changed,
            "planning_method": "ai" if ai_assignments else "automatic",
            "message": (
                "Deine Woche wurde mit vollständig berechenbaren Rezepten geplant."
                if changed
                else "Alle Mahlzeiten dieser Woche sind bereits geplant."
            ),
        })


class WeeklyPlanShoppingListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        try:
            start, end = request_range(request)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        if planner_locked(request, start, end):
            return premium_required_response(
                "planner_shopping_list",
                "Die Einkaufsliste aus weiteren Wochen ist in Premium enthalten.",
            )

        entries = list(entries_for_range(
            request.user,
            start,
            end,
            include_products=True,
        ))
        if not entries:
            return Response(
                {"detail": "Plane zuerst mindestens eine Mahlzeit für diese Woche."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        included_pantry_ids = request.data.get("included_pantry_product_ids")
        if included_pantry_ids is not None:
            if not isinstance(included_pantry_ids, list):
                return Response(
                    {"detail": "Die ausgewählten Vorratszutaten sind ungültig."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                included_pantry_ids = {int(value) for value in included_pantry_ids}
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Die ausgewählten Vorratszutaten sind ungültig."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        grouped = {}
        ingredient_lines = 0
        for entry in entries:
            recipe_servings = Decimal(entry.recipe.servings or 1)
            factor = Decimal(entry.servings) / recipe_servings
            for ingredient in entry.recipe.ingredients.all():
                if (
                    included_pantry_ids is not None
                    and ingredient.product is not None
                    and ingredient.product.is_common_pantry
                    and ingredient.product_id not in included_pantry_ids
                ):
                    continue
                ingredient_lines += 1
                product_id = ingredient.product_id
                name = ingredient.name or (ingredient.product.name if ingredient.product else "Zutat")
                unit = str(ingredient.unit or "").strip()
                key = (product_id or name.casefold(), unit.casefold())
                if key not in grouped:
                    grouped[key] = {
                        "product": ingredient.product,
                        "name": name,
                        "unit": unit,
                        "notes": [],
                        "quantity": Decimal("0") if ingredient.quantity is not None else None,
                        "fallback_price": Decimal("0"),
                        "has_fallback_price": False,
                        "snapshot": {
                            field: getattr(ingredient, field)
                            for field in PRICE_SNAPSHOT_FIELDS
                        },
                    }
                item = grouped[key]
                ingredient_note = str(ingredient.note or "").strip()
                if ingredient_note and ingredient_note not in item["notes"]:
                    item["notes"].append(ingredient_note)
                if ingredient.quantity is not None:
                    if item["quantity"] is None:
                        item["quantity"] = Decimal("0")
                    item["quantity"] += ingredient.quantity * factor
                if ingredient.estimated_price is not None:
                    item["fallback_price"] += ingredient.estimated_price * factor
                    item["has_fallback_price"] = True
                if item["snapshot"]["package_price"] is None and ingredient.package_price is not None:
                    item["snapshot"] = {
                        field: getattr(ingredient, field)
                        for field in PRICE_SNAPSHOT_FIELDS
                    }

        shopping_list = get_primary_list(request.user)
        new_items = []
        weekly_plan_note = f"Wochenplan {start.strftime('%d.%m.')}–{end.strftime('%d.%m.%Y')}"
        for item in grouped.values():
            snapshot = item["snapshot"]
            estimated_price = None
            if snapshot["package_price"] is not None:
                estimated_price = scaled_price(
                    snapshot["package_price"],
                    snapshot["package_quantity"],
                    snapshot["package_unit"],
                    item["quantity"],
                    item["unit"],
                    mode="purchase",
                )
            elif item["has_fallback_price"]:
                estimated_price = item["fallback_price"]

            ingredient_note = ", ".join(item["notes"])
            if ingredient_note:
                available_length = 255 - len(weekly_plan_note) - 2
                ingredient_note = ingredient_note[:available_length].rstrip(" ,")
            combined_note = (
                f"{ingredient_note}, {weekly_plan_note}"
                if ingredient_note
                else weekly_plan_note
            )

            new_items.append(SavedListItem(
                saved_list=shopping_list,
                created_by=request.user,
                product=item["product"],
                name=item["name"][:100],
                quantity=(
                    item["quantity"].quantize(Decimal("0.01"))
                    if item["quantity"] is not None
                    else None
                ),
                unit=item["unit"][:30],
                note=combined_note,
                is_checked=False,
                estimated_price=(
                    estimated_price.quantize(Decimal("0.01"))
                    if estimated_price is not None
                    else None
                ),
                price_min=None,
                price_max=None,
                **snapshot,
            ))

        SavedListItem.objects.bulk_create(new_items)
        touch_saved_list(shopping_list.id, request.user, "items.added", notify=True)
        shopping_list = (
            SavedList.objects
            .select_related("user")
            .prefetch_related("memberships", "items__product")
            .get(pk=shopping_list.pk)
        )
        return Response({
            "shopping_list": PrimaryListSerializer(shopping_list, context={"request": request}).data,
            "meal_count": len(entries),
            "ingredient_count": ingredient_lines,
            "product_count": len(new_items),
            "message": f"{len(new_items)} Produkte wurden zur Einkaufsliste hinzugefügt.",
        })
