import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from openai import APITimeoutError

from products.models import IngredientPriceReference, Product, ProductUnitConversion
from products.catalog import sync_curated_unit_conversion
from .models import Ingredients, Recipe
from .serializers import RecipeSerializer, calculate_recipe_price
from .storage import prepare_recipe_image
from users.models import AIRecipeUsage, UserSettings

from .ai_service import RecipeGenerationError, generate_recipe_with_ai


class RecipeSerializerTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="recipe-test",
            email="recipe@example.com",
            password="test-password",
        )
        self.product = Product.objects.create(
            name="Tomate roh",
            canonical_name="Tomate",
            source="bls",
            external_id="G520100",
            is_recipe_ingredient=True,
            calories_per_100g=Decimal("20"),
            protein_per_100g=Decimal("1"),
            carbohydrates_per_100g=Decimal("3.5"),
            fat_per_100g=Decimal("0.2"),
            fiber_per_100g=Decimal("1.1"),
        )
        IngredientPriceReference.objects.create(
            canonical_name="Tomate",
            category_tag="en:tomatoes",
            basis="kg",
            median_price=Decimal("3.00"),
            price_min=Decimal("2.50"),
            price_max=Decimal("3.50"),
            observation_count=12,
            location_count=4,
            confidence="high",
            is_active=True,
        )

    def test_quick_recipe_without_instructions_is_valid(self):
        serializer = RecipeSerializer(data={
            "name": "Schnelles Rezept",
            "description": "",
            "servings": 2,
            "preparation_time": None,
            "category": "dinner",
            "instructions": "",
            "notes": "",
            "ingredients": [{"product": self.product.id, "name": "Tomate", "quantity": "200", "unit": "g", "note": ""}],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        recipe = serializer.save()
        self.assertEqual(recipe.instructions, "")

    def test_recipe_ignores_manual_prices_and_calculates_price_and_nutrition(self):
        serializer = RecipeSerializer(data={
            "name": "Tomatenrezept",
            "description": "",
            "servings": 2,
            "preparation_time": 15,
            "category": "dinner",
            "instructions": "1. Schneiden",
            "notes": "",
            "estimated_price": "99.00",
            "ingredients": [{
                "product": self.product.id,
                "name": "Fantasiename",
                "quantity": "200",
                "unit": "g",
                "note": "in kleine Würfel schneiden",
                "estimated_price": "88.00",
                "price_source": "manual",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        recipe = serializer.save()
        ingredient = recipe.ingredients.get()
        self.assertEqual(ingredient.name, "Tomate")
        self.assertEqual(ingredient.note, "in kleine Würfel schneiden")
        self.assertEqual(ingredient.estimated_price, Decimal("0.60"))
        self.assertEqual(ingredient.price_source, "open_prices_category")
        self.assertEqual(recipe.estimated_price, Decimal("0.60"))
        self.assertEqual(recipe.calories, Decimal("20.00"))

    def test_new_recipe_rejects_unverified_free_text_ingredient(self):
        serializer = RecipeSerializer(data={
            "name": "Familienrezept", "servings": 2, "category": "dinner",
            "instructions": "1. Vermengen", "ingredients": [{
                "product": None, "name": "Omas Gewürzmischung",
                "quantity": "1", "unit": "Prise",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("Produktvorschlägen", str(serializer.errors["ingredients"]))

    def test_unchanged_legacy_free_text_ingredient_survives_recipe_edit(self):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Altes Familienrezept",
            servings=2,
            category="dinner",
            instructions="1. Vermengen",
        )
        legacy = Ingredients.objects.create(
            recipe=recipe,
            product=None,
            name="Omas Gewürzmischung",
            quantity=Decimal("1"),
            unit="Prise",
        )
        serializer = RecipeSerializer(recipe, data={
            "name": recipe.name,
            "servings": 2,
            "category": "dinner",
            "instructions": recipe.instructions,
            "ingredients": [{
                "id": legacy.id,
                "product": None,
                "name": legacy.name,
                "quantity": "2",
                "unit": "Prise",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated = serializer.save()
        ingredient = updated.ingredients.get()
        self.assertIsNone(ingredient.product)
        self.assertEqual(ingredient.name, "Omas Gewürzmischung")
        self.assertEqual(ingredient.quantity, Decimal("2"))

    def test_changed_legacy_free_text_ingredient_requires_catalog_selection(self):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Altes Familienrezept",
            servings=2,
            category="dinner",
            instructions="1. Vermengen",
        )
        legacy = Ingredients.objects.create(
            recipe=recipe,
            product=None,
            name="Omas Gewürzmischung",
            quantity=Decimal("1"),
            unit="Prise",
        )
        serializer = RecipeSerializer(recipe, data={
            "name": recipe.name,
            "servings": 2,
            "category": "dinner",
            "instructions": recipe.instructions,
            "ingredients": [{
                "id": legacy.id,
                "product": None,
                "name": "Neue freie Zutat",
                "quantity": "1",
                "unit": "Prise",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})

        self.assertFalse(serializer.is_valid())
        self.assertIn("Produktvorschlägen", str(serializer.errors["ingredients"]))

    def test_recipe_summary_endpoint_returns_card_data_without_nested_ingredients(self):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Schnelle Übersicht",
            description="Leichtgewichtige Rezeptkarte",
            servings=2,
            preparation_time=15,
            category="lunch",
            instructions="1. Kochen",
        )
        Ingredients.objects.create(
            recipe=recipe,
            product=self.product,
            name="Tomate",
            quantity=Decimal("100"),
            unit="g",
        )
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get("/recipes/", {"summary": "1"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Schnelle Übersicht")
        self.assertEqual(response.data[0]["ingredient_count"], 1)
        self.assertNotIn("ingredients", response.data[0])
        self.assertNotIn("instructions", response.data[0])

    def test_owner_can_create_and_edit_recipe_through_api(self):
        client = APIClient()
        client.force_authenticate(self.user)
        payload = {
            "name": "Tomatensalat",
            "description": "Schnell",
            "servings": 2,
            "preparation_time": 10,
            "category": "lunch",
            "instructions": "1. Schneiden\n2. Servieren",
            "notes": "",
            "ingredients": [{
                "product": self.product.id,
                "name": "Tomate",
                "quantity": "200",
                "unit": "g",
                "note": "gewürfelt",
            }],
        }

        created = client.post("/recipes/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        recipe_id = created.data["id"]
        self.assertEqual(created.data["ingredients"][0]["note"], "gewürfelt")

        updated = client.patch(
            f"/recipes/{recipe_id}/",
            {"name": "Tomatensalat mit Kräutern", "description": "Bearbeitet"},
            format="json",
        )

        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["name"], "Tomatensalat mit Kräutern")
        self.assertEqual(updated.data["description"], "Bearbeitet")
        self.assertEqual(updated.data["ingredients"][0]["product"], self.product.id)

    @override_settings(OPENAI_API_KEY="test-key", OPENAI_RECIPE_MODEL="test-model")
    @patch("recipes.ai_service.OpenAI")
    def test_ai_recipe_uses_verified_product_and_returns_nutrition(self, openai_mock):
        openai_mock.return_value.responses.create.return_value.output_text = json.dumps({
            "name": "Tomatensalat",
            "description": "Ein schneller Salat.",
            "servings": 2,
            "preparation_time": 10,
            "category": "lunch",
            "ingredients": [{
                "product_id": self.product.id,
                "quantity": 200,
                "unit": "g",
            }],
            "steps": ["Tomaten schneiden und servieren."],
            "notes": "Frisch genießen.",
        })

        result = generate_recipe_with_ai({
            "idea": "Tomatensalat",
            "available_ingredients": "Tomate",
            "avoid_ingredients": "",
            "diet": "vegan",
            "servings": 2,
            "max_time": 15,
            "category": "lunch",
        })

        self.assertTrue(result["nutrition_complete"])
        self.assertEqual(result["ingredients"][0]["product"], self.product.id)
        self.assertEqual(result["ingredients"][0]["name"], "Tomate")
        self.assertEqual(result["nutrition"]["calories"], 20.0)
        openai_mock.assert_called_once_with(
            api_key="test-key",
            timeout=90.0,
            max_retries=0,
        )
        request = openai_mock.return_value.responses.create.call_args.kwargs
        self.assertEqual(request["reasoning"], {"effort": "low"})
        self.assertEqual(request["max_output_tokens"], 3000)
        self.assertFalse(request["store"])

    @override_settings(
        OPENAI_API_KEY="test-key",
        OPENAI_RECIPE_MODEL="test-model",
        OPENAI_RECIPE_TIMEOUT_SECONDS=90.0,
        OPENAI_RECIPE_MAX_RETRIES=0,
        OPENAI_RECIPE_MAX_OUTPUT_TOKENS=3000,
    )
    @patch("recipes.ai_service.OpenAI")
    def test_ai_recipe_timeout_has_specific_error(self, openai_mock):
        # Ohne __init__ erzeugt: Der Konstruktor erwartet je nach
        # openai-Version ein vollständiges HTTP-Request-Objekt. Für den Test
        # zählt nur der Fehlertyp.
        openai_mock.return_value.responses.create.side_effect = (
            APITimeoutError.__new__(APITimeoutError)
        )

        with self.assertRaises(RecipeGenerationError) as raised:
            generate_recipe_with_ai({
                "idea": "Tomatensalat",
                "available_ingredients": "Tomate",
                "servings": 2,
                "max_time": 15,
                "category": "lunch",
            })

        self.assertEqual(raised.exception.code, "recipe_generation_timeout")
        self.assertEqual(raised.exception.status_code, 504)
        self.assertIn("zu lange gedauert", str(raised.exception))

    def test_image_crop_is_saved_and_defaults_to_center(self):
        serializer = RecipeSerializer(data={
            "name": "Bildausschnitt", "servings": 2, "category": "dinner",
            "instructions": "1. Kochen", "image_position_x": 24,
            "image_position_y": 78, "image_zoom": 145, "ingredients": [{
                "product": self.product.id, "name": "Tomate",
                "quantity": "100", "unit": "g",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        recipe = serializer.save()
        self.assertEqual(recipe.image_position_x, 24)
        self.assertEqual(recipe.image_position_y, 78)
        self.assertEqual(recipe.image_zoom, 145)

        centered = Recipe.objects.create(
            user=self.user, name="Mittig", servings=1,
            category="other", instructions="1. Fertig",
        )
        self.assertEqual(centered.image_position_x, 50)
        self.assertEqual(centered.image_position_y, 50)
        self.assertEqual(centered.image_zoom, 100)

    def test_image_crop_rejects_values_outside_frame(self):
        serializer = RecipeSerializer(data={
            "name": "Ungültiger Ausschnitt", "servings": 2, "category": "dinner",
            "instructions": "1. Kochen", "image_position_x": 101,
            "image_position_y": -1, "image_zoom": 201, "ingredients": [{
                "product": self.product.id, "name": "Tomate",
                "quantity": "100", "unit": "g",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("image_position_x", serializer.errors)
        self.assertIn("image_position_y", serializer.errors)
        self.assertIn("image_zoom", serializer.errors)

    def test_canned_tomato_nutrition_uses_full_can_weight(self):
        tomatoes = Product.objects.create(
            name="Tomaten Konserve", canonical_name="Dosentomaten",
            source="bls", external_id="dose-test", is_recipe_ingredient=True,
            calories_per_100g=Decimal("19"), protein_per_100g=Decimal("1.15"),
            carbohydrates_per_100g=Decimal("2.54"), fat_per_100g=Decimal("0.2"),
            fiber_per_100g=Decimal("1.0"),
        )
        sync_curated_unit_conversion(tomatoes)
        serializer = RecipeSerializer(data={
            "name": "Dosentest", "servings": 1, "category": "dinner",
            "instructions": "1. Kochen", "ingredients": [{
                "product": tomatoes.id, "name": "Dosentomaten",
                "quantity": "1", "unit": "Dose",
            }],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        recipe = serializer.save()
        self.assertEqual(recipe.calories, Decimal("76.00"))

    def test_non_ingredient_product_is_rejected(self):
        prepared = Product.objects.create(
            name="Kürbissuppe",
            canonical_name="Kürbissuppe",
            source="bls",
            external_id="X490263",
            is_recipe_ingredient=False,
        )
        serializer = RecipeSerializer(data={
            "name": "Nicht erlaubt",
            "description": "",
            "servings": 2,
            "category": "dinner",
            "instructions": "1. Öffnen",
            "ingredients": [{"product": prepared.id, "quantity": "1", "unit": "Stück"}],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("product", serializer.errors["ingredients"][0])

    def test_ingredient_without_complete_nutrition_is_rejected(self):
        incomplete = Product.objects.create(
            name="Mangold roh",
            canonical_name="Mangold",
            source="bls",
            external_id="G480100",
            is_recipe_ingredient=True,
            calories_per_100g=Decimal("19"),
        )
        serializer = RecipeSerializer(data={
            "name": "Unvollständige Nährwerte",
            "description": "",
            "servings": 2,
            "category": "dinner",
            "instructions": "1. Kochen",
            "ingredients": [{"product": incomplete.id, "quantity": "100", "unit": "g"}],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("Nährwerte", str(serializer.errors["ingredients"][0]["product"][0]))

    def test_stale_prepared_meal_flag_cannot_bypass_runtime_filter(self):
        prepared = Product.objects.create(
            name="Chili sin carne",
            canonical_name="Chili sin carne",
            source="bls",
            external_id="X4A8000",
            is_recipe_ingredient=True,
        )
        serializer = RecipeSerializer(data={
            "name": "Nicht erlaubt",
            "description": "",
            "servings": 2,
            "category": "dinner",
            "instructions": "1. Öffnen",
            "ingredients": [{"product": prepared.id, "quantity": "1", "unit": "Stück"}],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertFalse(serializer.is_valid())
        self.assertIn("product", serializer.errors["ingredients"][0])

    def test_piece_ingredient_uses_average_weight_for_nutrition(self):
        banana = Product.objects.create(
            name="Banane roh",
            canonical_name="Banane",
            source="bls",
            external_id="F110100",
            is_recipe_ingredient=True,
            calories_per_100g=Decimal("89"),
            protein_per_100g=Decimal("1.1"),
            carbohydrates_per_100g=Decimal("22.8"),
            fat_per_100g=Decimal("0.3"),
            fiber_per_100g=Decimal("2.6"),
        )
        ProductUnitConversion.objects.create(
            product=banana, unit="Stück", grams_per_unit=Decimal("120"),
            source="Geprüfte Portionsreferenz", confidence="reference",
        )
        IngredientPriceReference.objects.create(
            canonical_name="Banane",
            category_tag="en:bananas",
            basis="kg",
            median_price=Decimal("2.00"),
            observation_count=1,
            location_count=1,
            confidence="low",
            is_active=True,
        )
        serializer = RecipeSerializer(data={
            "name": "Bananenrezept",
            "description": "",
            "servings": 1,
            "preparation_time": 5,
            "category": "snack",
            "instructions": "1. Schälen",
            "ingredients": [{"product": banana.id, "quantity": "1", "unit": "Stück"}],
        }, context={"request": SimpleNamespace(user=self.user)})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        recipe = serializer.save()
        self.assertEqual(recipe.calories, Decimal("106.80"))
        self.assertEqual(recipe.estimated_price, Decimal("0.24"))

    def test_price_is_hidden_below_seventy_percent_coverage(self):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Unvollständige Preise",
            servings=2,
            category="dinner",
            instructions="1. Kochen",
        )
        ingredients = [
            Ingredients.objects.create(
                recipe=recipe, product=self.product, name=f"Zutat {index}",
                quantity=Decimal("100"), unit="g",
                estimated_price=price, price_source="open_prices_category" if price else "",
            )
            for index, price in enumerate((Decimal("1.00"), Decimal("2.00"), None), start=1)
        ]
        calculate_recipe_price(recipe, ingredients)
        recipe.refresh_from_db()
        data = RecipeSerializer(recipe).data
        self.assertIsNone(recipe.estimated_price)
        self.assertEqual(data["price_ingredient_count"], 2)
        self.assertEqual(data["price_missing_ingredient_count"], 1)
        self.assertEqual(data["price_coverage_percent"], 67)
        self.assertFalse(data["price_is_sufficient"])

    def test_partial_price_is_shown_at_seventy_percent_coverage(self):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Ausreichende Preise",
            servings=2,
            category="dinner",
            instructions="1. Kochen",
        )
        ingredients = [
            Ingredients.objects.create(
                recipe=recipe, product=self.product, name=f"Zutat {index}",
                quantity=Decimal("100"), unit="g",
                estimated_price=price, price_source="open_prices_category" if price else "",
            )
            for index, price in enumerate(
                (Decimal("1.00"), Decimal("2.00"), Decimal("3.00"), None), start=1
            )
        ]
        calculate_recipe_price(recipe, ingredients)
        recipe.refresh_from_db()
        data = RecipeSerializer(recipe).data
        self.assertEqual(recipe.estimated_price, Decimal("6.00"))
        self.assertEqual(data["price_coverage_percent"], 75)
        self.assertFalse(data["price_is_complete"])
        self.assertTrue(data["price_is_sufficient"])

    def test_recipe_image_is_optimized_as_webp(self):
        source = BytesIO()
        Image.new("RGB", (2400, 1200), color=(87, 126, 99)).save(source, format="JPEG")
        upload = SimpleUploadedFile(
            "gericht.jpg",
            source.getvalue(),
            content_type="image/jpeg",
        )

        optimized = prepare_recipe_image(upload)

        with Image.open(BytesIO(optimized)) as image:
            self.assertEqual(image.format, "WEBP")
            self.assertLessEqual(max(image.size), 1600)

    @patch("recipes.serializers.get_recipe_image_url", return_value="https://example.test/image.webp")
    @patch("recipes.views.upload_recipe_image", return_value="recipes/1/test.webp")
    def test_authenticated_owner_can_upload_recipe_image(self, upload_mock, _url_mock):
        recipe = Recipe.objects.create(
            user=self.user,
            name="Bildrezept",
            servings=2,
            category="dinner",
            instructions="1. Kochen",
        )
        client = APIClient()
        client.force_authenticate(self.user)
        upload = SimpleUploadedFile(
            "gericht.jpg",
            b"mock-image-content",
            content_type="image/jpeg",
        )

        response = client.post(f"/recipes/{recipe.id}/image/", {"image": upload}, format="multipart")

        self.assertEqual(response.status_code, 200)
        recipe.refresh_from_db()
        self.assertEqual(recipe.image_key, "recipes/1/test.webp")
        self.assertEqual(response.data["image_url"], "https://example.test/image.webp")
        upload_mock.assert_called_once()

    @patch("recipes.views.upload_recipe_image", return_value="recipes/2/forbidden.webp")
    def test_other_user_cannot_upload_recipe_image(self, upload_mock):
        other_user = get_user_model().objects.create_user(
            username="other-user",
            email="other@example.com",
            password="test-password",
        )
        recipe = Recipe.objects.create(
            user=other_user,
            name="Fremdes Rezept",
            servings=2,
            category="dinner",
            instructions="1. Kochen",
        )
        client = APIClient()
        client.force_authenticate(self.user)
        upload = SimpleUploadedFile("gericht.jpg", b"content", content_type="image/jpeg")

        response = client.post(f"/recipes/{recipe.id}/image/", {"image": upload}, format="multipart")

        self.assertEqual(response.status_code, 404)
        upload_mock.assert_not_called()


@override_settings(
    PREMIUM_ENFORCEMENT_ENABLED=False,
    AI_RECIPE_FREE_MONTHLY_LIMIT=5,
    AI_RECIPE_PREMIUM_MONTHLY_LIMIT=50,
)
class AIRecipeUsageApiTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="ai-usage",
            email="ai-usage@example.com",
            password="test-password",
        )
        self.client.force_authenticate(self.user)
        self.payload = {
            "idea": "Tomatensalat",
            "available_ingredients": "Tomate",
            "avoid_ingredients": "",
            "diet": "vegan",
            "servings": 2,
            "max_time": 20,
            "category": "lunch",
        }

    def test_start_phase_gives_every_user_fifty_generations(self):
        response = self.client.get("/recipes/ai-usage/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["plan"], "premium")
        self.assertEqual(response.data["limit"], 50)
        self.assertEqual(response.data["remaining"], 50)

    @patch("recipes.views.generate_recipe_with_ai")
    def test_successful_generation_uses_one_credit(self, generator):
        generator.return_value = {"name": "Tomatensalat"}

        response = self.client.post("/recipes/generate/", self.payload, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["ai_usage"]["used"], 1)
        self.assertEqual(response.data["ai_usage"]["remaining"], 49)

    @patch("recipes.views.generate_recipe_with_ai")
    def test_failed_generation_refunds_credit(self, generator):
        generator.side_effect = RecipeGenerationError("KI nicht erreichbar")

        response = self.client.post("/recipes/generate/", self.payload, format="json")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data["code"], "recipe_generation_failed")
        self.assertEqual(response.data["ai_usage"]["remaining"], 50)
        usage = AIRecipeUsage.objects.get(user=self.user)
        self.assertEqual(usage.generations_used, 0)

    @patch("recipes.views.generate_recipe_with_ai")
    def test_generation_timeout_returns_specific_response(self, generator):
        generator.side_effect = RecipeGenerationError(
            "Die Rezeptgenerierung hat zu lange gedauert.",
            code="recipe_generation_timeout",
            status_code=504,
        )

        response = self.client.post("/recipes/generate/", self.payload, format="json")

        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.data["code"], "recipe_generation_timeout")
        self.assertEqual(response.data["ai_usage"]["remaining"], 50)

    def test_generation_is_blocked_after_limit(self):
        AIRecipeUsage.objects.create(
            user=self.user,
            period_start=timezone.localdate().replace(day=1),
            generations_used=50,
        )

        response = self.client.post("/recipes/generate/", self.payload, format="json")

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["code"], "ai_recipe_quota_exceeded")
        self.assertEqual(response.data["ai_usage"]["remaining"], 0)

    def test_old_month_usage_is_reset_automatically(self):
        this_month = timezone.localdate().replace(day=1)
        previous_month = (this_month - timedelta(days=1)).replace(day=1)
        AIRecipeUsage.objects.create(
            user=self.user,
            period_start=previous_month,
            generations_used=49,
        )

        response = self.client.get("/recipes/ai-usage/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["used"], 0)
        self.assertEqual(response.data["remaining"], 50)

    @override_settings(PREMIUM_ENFORCEMENT_ENABLED=True)
    def test_future_free_and_premium_limits_are_ready(self):
        response = self.client.get("/recipes/ai-usage/")
        self.assertEqual(response.data["plan"], "free")
        self.assertEqual(response.data["limit"], 5)

        user_settings = UserSettings.objects.get(user=self.user)
        user_settings.premium_active = True
        user_settings.save(update_fields=["premium_active", "updated_at"])

        response = self.client.get("/recipes/ai-usage/")
        self.assertEqual(response.data["plan"], "premium")
        self.assertEqual(response.data["limit"], 50)


@override_settings(
    RECIPE_LIMIT_BASIC=2,
    RECIPE_IMAGE_LIMIT_BASIC=1,
    PREMIUM_ENFORCEMENT_ENABLED=True,
)
class RecipeAbuseLimitTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="limit-user", email="limit@example.com", password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def make_recipe(self, name, image_key=""):
        return Recipe.objects.create(
            user=self.user, name=name, servings=2, category="dinner",
            instructions="1. Kochen", image_key=image_key,
        )

    def payload(self):
        return {
            "name": "Noch eins", "servings": 2, "category": "dinner",
            "instructions": "1. Kochen", "ingredients": [],
        }

    def test_recipe_limit_blocks_new_recipes(self):
        self.make_recipe("Eins")
        self.make_recipe("Zwei")
        response = self.client.post("/recipes/", self.payload(), format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "limit_reached")
        self.assertEqual(Recipe.objects.filter(user=self.user).count(), 2)

    def test_community_snapshots_do_not_count(self):
        self.make_recipe("Eins")
        Recipe.objects.create(
            user=self.user, name="Snapshot", servings=2, category="dinner",
            instructions="1. Kochen", is_community_snapshot=True,
        )
        response = self.client.post("/recipes/", self.payload(), format="json")
        self.assertNotEqual(response.status_code, 403)

    @patch("recipes.views.upload_recipe_image", return_value="recipes/1/new.webp")
    def test_image_limit_blocks_new_images_but_allows_replacing(self, upload_mock):
        with_image = self.make_recipe("Mit Bild", image_key="recipes/1/old.webp")
        without_image = self.make_recipe("Ohne Bild")

        def upload(recipe):
            file = SimpleUploadedFile("bild.jpg", b"x", content_type="image/jpeg")
            return self.client.post(f"/recipes/{recipe.id}/image/", {"image": file}, format="multipart")

        response = upload(without_image)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "limit_reached")
        upload_mock.assert_not_called()

        with patch("recipes.views.delete_recipe_image_if_unused"):
            response = upload(with_image)
        self.assertEqual(response.status_code, 200)

    def test_premium_gets_higher_limits(self):
        UserSettings.objects.update_or_create(user=self.user, defaults={"premium_active": True})
        self.make_recipe("Eins")
        self.make_recipe("Zwei")
        with override_settings(RECIPE_LIMIT_PREMIUM=5):
            response = self.client.post("/recipes/", self.payload(), format="json")
        self.assertNotEqual(response.status_code, 403)

    @override_settings(RECIPE_THROTTLES_ENABLED=True)
    def test_daily_create_throttle(self):
        from django.core.cache import cache
        from .throttles import RecipeCreateThrottle

        cache.clear()
        with patch.object(RecipeCreateThrottle, "rate", "1/day"), \
                override_settings(RECIPE_LIMIT_BASIC=100):
            first = self.client.post("/recipes/", self.payload(), format="json")
            second = self.client.post("/recipes/", self.payload(), format="json")
        self.assertNotEqual(first.status_code, 429)
        self.assertEqual(second.status_code, 429)
        cache.clear()


class RecipeImageGenerationTests(TestCase):
    @override_settings(OPENAI_API_KEY="sk-test")
    def test_generated_image_is_decoded(self):
        import base64
        from .image_generation import build_prompt, generate_image_bytes

        fake = SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(b"img").decode())])
        with patch("openai.OpenAI") as client_class:
            client_class.return_value.images.generate.return_value = fake
            self.assertEqual(generate_image_bytes("Linsensuppe"), b"img")
            kwargs = client_class.return_value.images.generate.call_args.kwargs
        self.assertIn("Linsensuppe", kwargs["prompt"])
        self.assertIn("No text", build_prompt("Suppe"))
