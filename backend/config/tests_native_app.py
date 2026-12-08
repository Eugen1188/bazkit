from django.conf import settings
from django.test import TestCase


class NativeAppCorsTests(TestCase):
    def test_native_app_origins_are_allowed_by_default(self):
        self.assertIn("capacitor://localhost", settings.CORS_ALLOWED_ORIGINS)
        self.assertIn("https://localhost", settings.CORS_ALLOWED_ORIGINS)

    def test_preflight_from_ios_app_is_answered(self):
        response = self.client.options(
            "/health/",
            HTTP_ORIGIN="capacitor://localhost",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
        )
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            "capacitor://localhost",
        )
