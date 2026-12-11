from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework.test import APIClient, APITestCase

from community.models import CommunityComment, CommunityPost, CommunityReport
from recipes.models import Recipe


class StaffAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username="chef", email="chef@example.com", password="pw", is_staff=True,
        )
        self.member = User.objects.create_user(
            username="member", email="member@example.com", password="pw",
        )
        self.spammer = User.objects.create_user(
            username="spammer", email="spam@example.com", password="pw",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.staff)
        Recipe.objects.create(
            user=self.member, name="Suppe", servings=2, category="dinner",
            instructions="Kochen", image_key="recipes/2/a.webp",
        )
        self.post = CommunityPost.objects.create(
            author=self.spammer, post_type="thread", title="Billig kaufen", content="Spam-Link",
        )
        self.comment = CommunityComment.objects.create(
            post=self.post, author=self.spammer, content="Noch mehr Spam",
        )
        CommunityReport.objects.create(post=self.post, reporter=self.member, reason="spam")

    def test_normal_users_are_rejected(self):
        client = APIClient()
        client.force_authenticate(self.member)
        for path in ("/staff/stats/", "/staff/users/", "/staff/community/posts/"):
            self.assertEqual(client.get(path).status_code, 403, path)
        self.assertEqual(APIClient().get("/staff/stats/").status_code, 401)

    def test_stats(self):
        data = self.client.get("/staff/stats/").data
        self.assertEqual(data["users"]["total"], 3)
        self.assertEqual(len(data["users"]["signups_last_14_days"]), 14)
        self.assertEqual(data["content"]["recipes"], 1)
        self.assertEqual(data["content"]["recipes_with_image"], 1)
        self.assertEqual(data["content"]["community_posts"], 1)
        self.assertEqual(data["content"]["open_reports"], 1)

    def test_user_search_and_counts(self):
        data = self.client.get("/staff/users/", {"q": "member"}).data
        self.assertEqual(data["count"], 1)
        row = data["results"][0]
        self.assertEqual(row["recipes"], 1)
        self.assertEqual(row["recipes_with_image"], 1)

    def test_block_and_unblock_user(self):
        response = self.client.post(f"/staff/users/{self.spammer.id}/active/", {"is_active": False}, format="json")
        self.assertEqual(response.status_code, 200)
        self.spammer.refresh_from_db()
        self.assertFalse(self.spammer.is_active)
        self.client.post(f"/staff/users/{self.spammer.id}/active/", {"is_active": True}, format="json")
        self.spammer.refresh_from_db()
        self.assertTrue(self.spammer.is_active)

    def test_cannot_block_staff(self):
        response = self.client.post(f"/staff/users/{self.staff.id}/active/", {"is_active": False}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_reported_posts_first_and_delete(self):
        data = self.client.get("/staff/community/posts/", {"reported": "1"}).data
        self.assertEqual(data["results"][0]["id"], self.post.id)
        self.assertEqual(data["results"][0]["open_reports"], 1)
        response = self.client.delete(f"/staff/community/posts/{self.post.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(CommunityPost.objects.exists())

    def test_delete_comment_and_wipe_user_content(self):
        self.assertEqual(self.client.delete(f"/staff/community/comments/{self.comment.id}/").status_code, 204)
        response = self.client.delete(f"/staff/users/{self.spammer.id}/community/")
        self.assertEqual(response.data["posts_deleted"], 1)
        self.assertFalse(CommunityPost.objects.filter(author=self.spammer).exists())

    def test_report_status(self):
        report = CommunityReport.objects.get()
        response = self.client.post(
            f"/staff/community/reports/{report.id}/", {"status": "dismissed"}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        report.refresh_from_db()
        self.assertEqual(report.status, "dismissed")

    def test_make_staff_command(self):
        out = StringIO()
        call_command("make_staff", "member@example.com", stdout=out)
        self.member.refresh_from_db()
        self.assertTrue(self.member.is_staff)
        call_command("make_staff", "member@example.com", "--remove", stdout=out)
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_staff)
