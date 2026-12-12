import importlib
from decimal import Decimal

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import (
    PrimaryList, SavedList, SavedListItem, SavedListMembership, ShoppingList, ShoppingListItem,
)


class PrimaryListTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.anna = User.objects.create_user(username="anna", email="anna@example.com", password="pw")
        self.ben = User.objects.create_user(username="ben", email="ben@example.com", password="pw")

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_shopping_list_is_a_normal_primary_list(self):
        client = self.client_for(self.anna)
        response = client.get("/lists/shopping-list/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Einkaufsliste")
        self.assertTrue(response.data["is_owner"])
        self.assertEqual(response.data["member_count"], 1)

        created = client.post("/lists/shopping-list/items/", {"name": "Milch", "quantity": "1", "unit": "l"}, format="json")
        self.assertEqual(created.status_code, 201)

        overview = client.get("/lists/saved-lists/").data
        self.assertEqual(overview[0]["id"], response.data["id"])
        self.assertTrue(overview[0]["is_primary"])
        self.assertEqual(overview[0]["item_count"], 1)

    def test_household_shares_one_shopping_list(self):
        anna_list = self.client_for(self.anna).get("/lists/shopping-list/").data
        SavedListMembership.objects.create(
            saved_list_id=anna_list["id"], user=self.ben, role=SavedListMembership.EDITOR,
        )
        ben = self.client_for(self.ben)
        choice = ben.put("/lists/shopping-list/primary/", {"list_id": anna_list["id"]}, format="json")
        self.assertEqual(choice.status_code, 200)

        ben.post("/lists/shopping-list/items/", {"name": "Brot"}, format="json")
        anna_view = self.client_for(self.anna).get("/lists/shopping-list/").data
        self.assertEqual([item["name"] for item in anna_view["items"]], ["Brot"])
        self.assertEqual(anna_view["member_count"], 2)

        item_id = anna_view["items"][0]["id"]
        checked = ben.patch(f"/lists/shopping-list/items/{item_id}/", {"is_checked": True}, format="json")
        self.assertEqual(checked.status_code, 200)
        item = SavedListItem.objects.get(id=item_id)
        self.assertEqual(item.checked_by, self.ben)

    def test_viewer_cannot_use_list_as_shopping_list(self):
        anna_list = self.client_for(self.anna).get("/lists/shopping-list/").data
        SavedListMembership.objects.create(
            saved_list_id=anna_list["id"], user=self.ben, role=SavedListMembership.VIEWER,
        )
        response = self.client_for(self.ben).put("/lists/shopping-list/primary/", {"list_id": anna_list["id"]}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_leaving_shared_list_falls_back_to_own_list(self):
        anna_list = self.client_for(self.anna).get("/lists/shopping-list/").data
        membership = SavedListMembership.objects.create(
            saved_list_id=anna_list["id"], user=self.ben, role=SavedListMembership.EDITOR,
        )
        ben = self.client_for(self.ben)
        ben.put("/lists/shopping-list/primary/", {"list_id": anna_list["id"]}, format="json")
        membership.delete()
        own = ben.get("/lists/shopping-list/").data
        self.assertNotEqual(own["id"], anna_list["id"])
        self.assertTrue(own["is_owner"])

    def test_cannot_import_primary_list_into_itself(self):
        client = self.client_for(self.anna)
        list_id = client.get("/lists/shopping-list/").data["id"]
        response = client.post(f"/lists/shopping-list/add-saved-list/{list_id}/", {}, format="json")
        self.assertEqual(response.status_code, 400)


class ShoppingListMigrationTests(TestCase):
    def test_old_shopping_lists_are_moved(self):
        user = get_user_model().objects.create_user(username="old", email="old@example.com", password="pw")
        old = ShoppingList.objects.create(user=user)
        ShoppingListItem.objects.create(
            shopping_list=old, name="Mehl", quantity=Decimal("500"), unit="g", is_checked=True,
            estimated_price=Decimal("0.89"),
        )

        migration = importlib.import_module("lists.migrations.0010_move_shopping_lists")
        migration.forwards(django_apps, None)
        migration.forwards(django_apps, None)  # zweimal ausführen darf nichts doppeln

        choice = PrimaryList.objects.get(user=user)
        self.assertEqual(choice.saved_list.title, "Einkaufsliste")
        self.assertEqual(SavedList.objects.filter(user=user).count(), 1)
        item = choice.saved_list.items.get()
        self.assertEqual((item.name, item.quantity, item.unit, item.is_checked), ("Mehl", Decimal("500.00"), "g", True))
        self.assertEqual(item.estimated_price, Decimal("0.89"))
        # Die alte Liste bleibt als Sicherung unverändert.
        self.assertEqual(old.items.count(), 1)


class AccountDeletionTests(TestCase):
    def test_account_with_shared_shopping_list_and_messages_can_be_deleted(self):
        from friends.models import DirectMessage, Friendship
        User = get_user_model()
        anna = User.objects.create_user(username="del-anna", email="del-anna@example.com", password="pw")
        ben = User.objects.create_user(username="del-ben", email="del-ben@example.com", password="pw")
        Friendship.objects.create(requester=anna, addressee=ben, status=Friendship.ACCEPTED)
        DirectMessage.objects.create(sender=anna, recipient=ben, body="Hallo")
        anna_client = APIClient()
        anna_client.force_authenticate(anna)
        anna_list = anna_client.get("/lists/shopping-list/").data
        SavedListMembership.objects.create(saved_list_id=anna_list["id"], user=ben, role=SavedListMembership.EDITOR)
        ben_client = APIClient()
        ben_client.force_authenticate(ben)
        ben_client.put("/lists/shopping-list/primary/", {"list_id": anna_list["id"]}, format="json")

        response = anna_client.delete("/users/me/")
        self.assertIn(response.status_code, (200, 204))
        self.assertFalse(User.objects.filter(pk=anna.pk).exists())
        # Ben fällt automatisch auf eine eigene Einkaufsliste zurück.
        self.assertTrue(ben_client.get("/lists/shopping-list/").data["is_owner"])


class ListShoppingViewTests(TestCase):
    """Jede Liste nutzt dieselbe Einkaufsansicht."""

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="lv-owner", email="lv-owner@example.com", password="pw", first_name="Olga")
        self.viewer = User.objects.create_user(username="lv-viewer", email="lv-viewer@example.com", password="pw")
        self.stranger = User.objects.create_user(username="lv-x", email="lv-x@example.com", password="pw")
        self.party = SavedList.objects.create(user=self.owner, title="Party")
        SavedListMembership.objects.create(saved_list=self.party, user=self.viewer, role=SavedListMembership.VIEWER)

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_owner_edits_any_list_like_the_shopping_list(self):
        client = self.client_for(self.owner)
        url = f"/lists/saved-lists/{self.party.id}/shopping/"
        created = client.post(url + "items/", {"name": "Chips"}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["created_by_name"], "Olga")

        checked = client.patch(f"{url}items/{created.data['id']}/", {"is_checked": True}, format="json")
        self.assertEqual(checked.data["checked_by_name"], "Olga")

        view = client.get(url).data
        self.assertEqual(view["title"], "Party")
        self.assertEqual(view["access_role"], "owner")
        self.assertFalse(view["is_primary"])
        self.assertEqual(len(view["items"]), 1)

        self.assertEqual(client.delete(url).status_code, 200)
        self.assertFalse(SavedListItem.objects.filter(saved_list=self.party).exists())

    def test_viewer_can_read_but_not_change(self):
        client = self.client_for(self.viewer)
        url = f"/lists/saved-lists/{self.party.id}/shopping/"
        view = client.get(url)
        self.assertEqual(view.status_code, 200)
        self.assertFalse(view.data["can_edit"])
        self.assertEqual(client.post(url + "items/", {"name": "Bier"}, format="json").status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)

    def test_strangers_see_nothing(self):
        url = f"/lists/saved-lists/{self.party.id}/shopping/"
        self.assertEqual(self.client_for(self.stranger).get(url).status_code, 404)

    def test_copy_other_list_into_this_list(self):
        client = self.client_for(self.owner)
        drug = SavedList.objects.create(user=self.owner, title="Drogerie")
        SavedListItem.objects.create(saved_list=drug, name="Zahnpasta")
        response = client.post(f"/lists/saved-lists/{self.party.id}/shopping/add-saved-list/{drug.id}/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["name"] for item in response.data["items"]], ["Zahnpasta"])
