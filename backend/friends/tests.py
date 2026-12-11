from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase

from community.models import CommunityBlock
from lists.models import SavedList, SavedListItem, SavedListMembership
from recipes.models import Ingredients, Recipe

from .models import Friendship


class FriendTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.anna = User.objects.create_user(username="anna", email="anna@example.com", password="pw", first_name="Anna")
        self.ben = User.objects.create_user(username="ben", email="ben@example.com", password="pw", first_name="Ben")
        self.carl = User.objects.create_user(username="carl", email="carl@example.com", password="pw", first_name="Carl")
        self.client = APIClient()
        self.client.force_authenticate(self.anna)

    def as_user(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_request_by_email_and_accept(self):
        response = self.client.post("/friends/requests/", {"email": "BEN@example.com"}, format="json")
        self.assertEqual(response.status_code, 202)
        ben = self.as_user(self.ben)
        overview = ben.get("/friends/").data
        self.assertEqual(len(overview["incoming"]), 1)
        request_id = overview["incoming"][0]["request_id"]
        self.assertEqual(ben.post(f"/friends/requests/{request_id}/accept/").status_code, 200)
        self.assertTrue(Friendship.are_friends(self.anna, self.ben))
        self.assertEqual(self.client.get("/friends/").data["friends"][0]["user"]["name"], "Ben")

    def test_unknown_email_gives_same_answer(self):
        known = self.client.post("/friends/requests/", {"email": "ben@example.com"}, format="json")
        unknown = self.client.post("/friends/requests/", {"email": "nobody@example.com"}, format="json")
        self.assertEqual(known.status_code, unknown.status_code)
        self.assertEqual(known.data["detail"], unknown.data["detail"])

    def test_mutual_request_makes_friends(self):
        self.client.post("/friends/requests/", {"user_id": self.ben.id}, format="json")
        response = self.as_user(self.ben).post("/friends/requests/", {"user_id": self.anna.id}, format="json")
        self.assertEqual(response.data["state"], "friends")
        self.assertEqual(Friendship.objects.count(), 1)

    def test_blocked_users_cannot_be_requested(self):
        CommunityBlock.objects.create(blocker=self.ben, blocked=self.anna)
        self.client.post("/friends/requests/", {"user_id": self.ben.id}, format="json")
        self.assertFalse(Friendship.objects.exists())

    def test_decline_and_remove(self):
        self.client.post("/friends/requests/", {"user_id": self.ben.id}, format="json")
        row = Friendship.objects.get()
        self.as_user(self.ben).post(f"/friends/requests/{row.id}/decline/")
        self.assertFalse(Friendship.objects.exists())
        Friendship.objects.create(requester=self.anna, addressee=self.ben, status=Friendship.ACCEPTED)
        self.assertEqual(self.client.delete(f"/friends/users/{self.ben.id}/").status_code, 204)
        self.assertFalse(Friendship.objects.exists())

    def test_status_endpoint(self):
        self.assertEqual(self.client.get(f"/friends/users/{self.ben.id}/status/").data["state"], "none")
        self.client.post("/friends/requests/", {"user_id": self.ben.id}, format="json")
        self.assertEqual(self.client.get(f"/friends/users/{self.ben.id}/status/").data["state"], "outgoing")
        self.assertEqual(self.as_user(self.ben).get(f"/friends/users/{self.anna.id}/status/").data["state"], "incoming")

    def test_friends_can_be_added_to_a_list_directly(self):
        Friendship.objects.create(requester=self.anna, addressee=self.ben, status=Friendship.ACCEPTED)
        saved_list = SavedList.objects.create(user=self.anna, title="Leer")
        overview = self.client.get(f"/lists/saved-lists/{saved_list.id}/collaboration/").data
        self.assertEqual([f["user_id"] for f in overview["friends"]], [self.ben.id])

        response = self.client.post(
            f"/lists/saved-lists/{saved_list.id}/collaboration/", {"user_id": self.ben.id}, format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(SavedListMembership.objects.filter(saved_list=saved_list, user=self.ben).exists())
        overview = self.client.get(f"/lists/saved-lists/{saved_list.id}/collaboration/").data
        self.assertEqual(overview["friends"], [])

    def test_non_friends_cannot_be_added_directly(self):
        saved_list = SavedList.objects.create(user=self.anna, title="Leer")
        response = self.client.post(
            f"/lists/saved-lists/{saved_list.id}/collaboration/", {"user_id": self.carl.id}, format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(SavedListMembership.objects.exists())

    def test_empty_list_can_get_email_invitation(self):
        saved_list = SavedList.objects.create(user=self.anna, title="Leer")
        response = self.client.post(
            f"/lists/saved-lists/{saved_list.id}/collaboration/", {"email": "carl@example.com"}, format="json",
        )
        self.assertEqual(response.status_code, 201)


class AddRecipeToSavedListTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="koch", email="koch@example.com", password="pw")
        self.viewer = User.objects.create_user(username="gast", email="gast@example.com", password="pw")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.recipe = Recipe.objects.create(
            user=self.user, name="Suppe", servings=2, category="dinner", instructions="Kochen",
        )
        Ingredients.objects.create(recipe=self.recipe, name="Karotte", quantity=Decimal("200"), unit="g")
        Ingredients.objects.create(recipe=self.recipe, name="Zwiebel", quantity=Decimal("1"), unit="Stück")
        self.saved_list = SavedList.objects.create(user=self.user, title="Woche")

    def test_adds_all_ingredients_scaled(self):
        response = self.client.post(
            f"/lists/saved-lists/{self.saved_list.id}/add-recipe/{self.recipe.id}/",
            {"servings": 4}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["added"], 2)
        carrot = SavedListItem.objects.get(saved_list=self.saved_list, name="Karotte")
        self.assertEqual(carrot.quantity, Decimal("400.00"))
        self.assertIn("Suppe", carrot.note)

    def test_viewers_cannot_add(self):
        SavedListMembership.objects.create(saved_list=self.saved_list, user=self.viewer, role=SavedListMembership.VIEWER)
        other_recipe = Recipe.objects.create(user=self.viewer, name="X", servings=1, category="dinner", instructions="-")
        client = APIClient()
        client.force_authenticate(self.viewer)
        response = client.post(f"/lists/saved-lists/{self.saved_list.id}/add-recipe/{other_recipe.id}/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_foreign_recipe_is_rejected(self):
        other_recipe = Recipe.objects.create(user=self.viewer, name="X", servings=1, category="dinner", instructions="-")
        response = self.client.post(f"/lists/saved-lists/{self.saved_list.id}/add-recipe/{other_recipe.id}/", {}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_community_recipe_can_be_added(self):
        from community.models import CommunityPost
        other_recipe = Recipe.objects.create(user=self.viewer, name="Pelmeni", servings=2, category="dinner", instructions="-")
        Ingredients.objects.create(recipe=other_recipe, name="Mehl", quantity=Decimal("300"), unit="g")
        CommunityPost.objects.create(
            author=self.viewer, post_type=CommunityPost.POST_TYPE_RECIPE, recipe=other_recipe, title="Pelmeni",
        )
        response = self.client.post(f"/lists/saved-lists/{self.saved_list.id}/add-recipe/{other_recipe.id}/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["added"], 1)
