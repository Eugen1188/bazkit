"""Rezeptbilder per KI erzeugen (OpenAI Images API).

Wird aktuell nur für die Redaktionsrezepte der Community genutzt. Die Bilder
laufen durch dieselbe Aufbereitung wie Nutzer-Uploads (WebP, max. 1600 px)
und landen im selben Speicher.
"""

import base64
import logging
from uuid import uuid4

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile

from .storage import RecipeImageError, prepare_recipe_image, r2_client, r2_is_configured

logger = logging.getLogger(__name__)


class ImageGenerationError(Exception):
    pass


PROMPT_TEMPLATE = (
    "Appetizing, realistic food photograph of {dish}. Home-cooked look, natural "
    "daylight, shot at a 45 degree angle on a light wooden kitchen table, shallow "
    "depth of field. No text, no labels, no logos, no hands, no people."
)


def image_generation_available():
    return bool(settings.OPENAI_API_KEY) and r2_is_configured()


def build_prompt(dish):
    return PROMPT_TEMPLATE.format(dish=dish.strip().rstrip("."))


def generate_image_bytes(dish):
    from openai import OpenAI, OpenAIError

    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        timeout=settings.OPENAI_IMAGE_TIMEOUT_SECONDS,
        max_retries=1,
    )
    try:
        response = client.images.generate(
            model=settings.OPENAI_IMAGE_MODEL,
            prompt=build_prompt(dish),
            size=settings.OPENAI_IMAGE_SIZE,
            quality=settings.OPENAI_IMAGE_QUALITY,
            n=1,
        )
    except OpenAIError as error:
        raise ImageGenerationError(f"OpenAI: {error.__class__.__name__}") from error
    data = response.data[0] if response.data else None
    encoded = getattr(data, "b64_json", None)
    if not encoded:
        raise ImageGenerationError("OpenAI lieferte kein Bild.")
    return base64.b64decode(encoded)


def store_generated_image(raw_bytes, user_id):
    """Bereitet das Bild wie einen Upload auf und speichert es. Gibt den Schlüssel zurück."""
    upload = SimpleUploadedFile("generated.png", raw_bytes, content_type="image/png")
    try:
        body = prepare_recipe_image(upload)
    except RecipeImageError as error:
        raise ImageGenerationError(str(error)) from error
    image_key = f"recipes/{user_id}/{uuid4().hex}.webp"
    r2_client().put_object(
        Bucket=settings.R2_BUCKET_NAME,
        Key=image_key,
        Body=body,
        ContentType="image/webp",
        CacheControl="private, max-age=3600",
    )
    return image_key
