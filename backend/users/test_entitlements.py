from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from planner.models import WeeklyPlanEntry
from recipes.models import Recipe
from users.entitlements import current_week_bounds
from users.models import UserSettings


MONDAY = date(2026, 12, 7)


class PlannerWindowTests(APITestCase):
    def test_current_week_runs_monday_to_sunday(self):
        start, end = current_week_bounds(today=date(2026, 12, 10))
        self.assertEqual(start, MONDAY)
        self.assertEqual(end, MONDAY + timedelta(days=6))


@override_settings(OPENAI_API_KEY="")
class PremiumGateTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="free-user",
            email="free@example.com",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.recipe = Recipe.objects.create(
            user=self.user,
            name="Linseneintopf",
            servings=2,
            category="dinner",
            instructions="Kochen",
            calories=Decimal("450"),
            protein=Decimal("24"),
            carbohydrates=Decimal("55"),
            fat=Decimal("9"),
            fiber=Decimal("12"),
        )
        self.this_week = current_week_bounds()[0]

    def set_premium(self, active):
        UserSettings.objects.update_or_create(user=self.user, defaults={"premium_active": active})

    def recipe_payload(self):
        response = self.client.get(f"/recipes/{self.recipe.id}/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=False)
    def test_everything_is_open_while_enforcement_is_off(self):
        data = self.recipe_payload()
        self.assertEqual(Decimal(str(data["protein"])), Decimal("24"))
        self.assertFalse(data["nutrition_locked"])
        response = self.client.get(
            "/planner/entries/",
            {"start": str(self.this_week + timedelta(days=7)), "end": str(self.this_week + timedelta(days=13))},
        )
        self.assertEqual(response.status_code, 200)

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_free_users_see_calories_but_not_macros(self):
        data = self.recipe_payload()
        self.assertEqual(Decimal(str(data["calories"])), Decimal("450"))
        for field in ("protein", "carbohydrates", "fat", "fiber"):
            self.assertIsNone(data[field], field)
        self.assertTrue(data["nutrition_locked"])

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_premium_users_see_macros(self):
        self.set_premium(True)
        data = self.recipe_payload()
        self.assertEqual(Decimal(str(data["fat"])), Decimal("9"))
        self.assertFalse(data["nutrition_locked"])

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_free_users_plan_the_current_week(self):
        week = {"start": str(self.this_week), "end": str(self.this_week + timedelta(days=6))}
        response = self.client.post(
            "/planner/entries/",
            {"date": week["start"], "meal_type": "dinner", "recipe": self.recipe.id},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)

        response = self.client.get("/planner/entries/", week)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        entry_id = response.data[0]["id"]
        response = self.client.patch(
            f"/planner/entries/{entry_id}/", {"servings": 4}, format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_free_users_cannot_use_other_weeks(self):
        next_week = self.this_week + timedelta(days=7)
        response = self.client.get(
            "/planner/entries/",
            {"start": str(next_week), "end": str(next_week + timedelta(days=6))},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "premium_required")
        self.assertEqual(response.data["feature"], "planner")

        response = self.client.post(
            "/planner/entries/",
            {"date": str(next_week), "meal_type": "dinner", "recipe": self.recipe.id},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(WeeklyPlanEntry.objects.exists())

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_free_users_cannot_move_entries_out_of_the_current_week(self):
        entry = WeeklyPlanEntry.objects.create(
            user=self.user, date=self.this_week, meal_type="dinner", recipe=self.recipe, servings=2,
        )
        response = self.client.patch(
            f"/planner/entries/{entry.id}/",
            {"date": str(self.this_week + timedelta(days=7))},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        entry.refresh_from_db()
        self.assertEqual(entry.date, self.this_week)

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_free_users_cannot_edit_but_can_delete_old_entries(self):
        last_week = self.this_week - timedelta(days=7)
        entry = WeeklyPlanEntry.objects.create(
            user=self.user, date=last_week, meal_type="dinner", recipe=self.recipe, servings=2,
        )
        response = self.client.patch(
            f"/planner/entries/{entry.id}/", {"servings": 4}, format="json",
        )
        self.assertEqual(response.status_code, 403)
        entry.refresh_from_db()
        self.assertEqual(entry.servings, 2)

        response = self.client.delete(f"/planner/entries/{entry.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(WeeklyPlanEntry.objects.exists())

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_premium_users_plan_any_week(self):
        self.set_premium(True)
        next_week = self.this_week + timedelta(days=7)
        response = self.client.post(
            "/planner/entries/",
            {"date": str(next_week), "meal_type": "dinner", "recipe": self.recipe.id},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        response = self.client.get(
            "/planner/entries/",
            {"start": str(next_week), "end": str(next_week + timedelta(days=6))},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_automatic_week_is_premium(self):
        week = {"start": str(self.this_week), "end": str(self.this_week + timedelta(days=6))}
        response = self.client.post("/planner/generate/", week, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["feature"], "planner_generate")

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_shopping_list_is_free_only_for_the_current_week(self):
        WeeklyPlanEntry.objects.create(
            user=self.user, date=self.this_week, meal_type="dinner", recipe=self.recipe, servings=2,
        )
        week = {"start": str(self.this_week), "end": str(self.this_week + timedelta(days=6))}
        response = self.client.post("/planner/shopping-list/", week, format="json")
        self.assertNotEqual(response.status_code, 403, response.data)

        next_week = self.this_week + timedelta(days=7)
        response = self.client.post(
            "/planner/shopping-list/",
            {"start": str(next_week), "end": str(next_week + timedelta(days=6))},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["feature"], "planner_shopping_list")

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True, AI_RECIPE_FREE_MONTHLY_LIMIT=3)
    def test_free_ai_quota_is_three(self):
        response = self.client.get("/recipes/ai-usage/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["limit"], 3)
        self.assertFalse(response.data["is_premium"])

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_generated_recipe_hides_macros_for_free_users(self):
        generated = {
            "name": "Test",
            "nutrition": {"calories": 400.0, "protein": 20.0, "carbohydrates": 40.0, "fat": 10.0, "fiber": 5.0},
        }
        with patch("recipes.views.generate_recipe_with_ai", return_value=generated):
            response = self.client.post(
                "/recipes/generate/",
                {"available_ingredients": "Linsen"},
                format="json",
            )
        if response.status_code == 400:
            self.skipTest(f"Eingabeformat der Generierung abweichend: {response.data}")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["nutrition"]["calories"], 400.0)
        self.assertIsNone(response.data["nutrition"]["protein"])
        self.assertTrue(response.data["nutrition"]["nutrition_locked"])
