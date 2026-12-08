from django.test import SimpleTestCase, override_settings


class PublicConfigTests(SimpleTestCase):
    @override_settings(ANALYTICS_SCRIPT_URL="", ANALYTICS_WEBSITE_ID="")
    def test_analytics_is_off_without_configuration(self):
        response = self.client.get("/public-config/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["analytics"])

    @override_settings(
        ANALYTICS_SCRIPT_URL="https://stats.bazkit.de/script.js",
        ANALYTICS_WEBSITE_ID="0f0e7a39-1111-4222-8333-444455556666",
    )
    def test_analytics_settings_are_exposed(self):
        response = self.client.get("/public-config/")
        self.assertEqual(
            response.json()["analytics"],
            {
                "script_url": "https://stats.bazkit.de/script.js",
                "website_id": "0f0e7a39-1111-4222-8333-444455556666",
            },
        )
