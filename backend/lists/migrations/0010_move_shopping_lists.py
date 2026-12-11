"""Übernimmt die bisherigen privaten Einkaufslisten in normale Listen.

Für jedes Konto mit einer alten Einkaufsliste entsteht eine Liste
"Einkaufsliste" mit denselben Einträgen (inkl. Häkchen und Preisen), die als
Hauptliste markiert wird. Die alten Tabellen bleiben unverändert erhalten,
damit im Notfall nichts verloren ist.
"""

from django.db import migrations

PRICE_FIELDS = [
    "estimated_price", "price_source", "price_currency", "price_date",
    "price_store", "price_sample_count", "price_min", "price_max",
    "package_price", "package_quantity", "package_unit",
]


def forwards(apps, schema_editor):
    ShoppingList = apps.get_model("lists", "ShoppingList")
    SavedList = apps.get_model("lists", "SavedList")
    SavedListItem = apps.get_model("lists", "SavedListItem")
    PrimaryList = apps.get_model("lists", "PrimaryList")

    for shopping_list in ShoppingList.objects.all().iterator():
        if PrimaryList.objects.filter(user_id=shopping_list.user_id).exists():
            continue
        saved_list = SavedList.objects.create(user_id=shopping_list.user_id, title="Einkaufsliste")
        items = [
            SavedListItem(
                saved_list=saved_list,
                product_id=item.product_id,
                name=item.name,
                quantity=item.quantity,
                unit=item.unit,
                note=item.note,
                is_checked=item.is_checked,
                created_at=item.created_at,
                created_by_id=shopping_list.user_id,
                **{field: getattr(item, field) for field in PRICE_FIELDS},
            )
            for item in shopping_list.items.all().order_by("created_at", "id")
        ]
        SavedListItem.objects.bulk_create(items)
        PrimaryList.objects.create(user_id=shopping_list.user_id, saved_list=saved_list)


def backwards(apps, schema_editor):
    # Die alten Einkaufslisten wurden nie verändert; es gibt nichts zurückzuspielen.
    pass


class Migration(migrations.Migration):
    dependencies = [("lists", "0009_primary_list")]
    operations = [migrations.RunPython(forwards, backwards)]
