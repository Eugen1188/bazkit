"""Verwaltung für den Betreiber: Statistik, Nutzer sperren, Community moderieren.

Alle Endpunkte sind nur für Konten mit ``is_staff`` erreichbar (siehe
``python manage.py make_staff``). Normale Nutzer bekommen 403.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.models import BillingAccount, PromoRedemption
from community.models import CommunityComment, CommunityPost, CommunityReport
from community.snapshots import delete_post_snapshot
from recipes.models import Recipe
from users.entitlements import user_has_premium
from users.models import AIRecipeUsage, UserSettings


PAGE_SIZE = 50


def _active_subscription_count(now):
    accounts = BillingAccount.objects.filter(premium_until__gt=now)
    return sum(1 for account in accounts if account.has_active_subscription(now))


class StaffStatsAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        User = get_user_model()
        now = timezone.now()
        month_start = timezone.localdate().replace(day=1)
        users = User.objects.all()
        own_recipes = Recipe.objects.filter(is_community_snapshot=False)

        signups = (
            users.filter(date_joined__gte=now - timedelta(days=13))
            .annotate(day=TruncDate("date_joined"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )
        signups_by_day = {row["day"].isoformat(): row["count"] for row in signups}
        today = timezone.localdate()
        signup_series = []
        for offset in range(13, -1, -1):
            day = (today - timedelta(days=offset)).isoformat()
            signup_series.append({"date": day, "count": signups_by_day.get(day, 0)})

        return Response({
            "users": {
                "total": users.count(),
                "verified": users.filter(email_verified_at__isnull=False).count(),
                "blocked": users.filter(is_active=False).count(),
                "new_7_days": users.filter(date_joined__gte=now - timedelta(days=7)).count(),
                "new_30_days": users.filter(date_joined__gte=now - timedelta(days=30)).count(),
                "active_30_days": users.filter(last_login__gte=now - timedelta(days=30)).count(),
                "signups_last_14_days": signup_series,
            },
            "premium": {
                "subscriptions": _active_subscription_count(now),
                "promo_codes": PromoRedemption.objects.filter(premium_until__gt=now)
                .values("user").distinct().count(),
                "manual": UserSettings.objects.filter(premium_active=True).count(),
                "renewing": BillingAccount.objects.filter(
                    premium_until__gt=now, will_renew=True,
                ).count(),
            },
            "content": {
                "recipes": own_recipes.count(),
                "recipes_with_image": own_recipes.exclude(image_key="").count(),
                "avatars": users.exclude(avatar_key="").count(),
                "community_posts": CommunityPost.objects.count(),
                "community_comments": CommunityComment.objects.count(),
                "open_reports": CommunityReport.objects.filter(status__in=["open", "reviewing"]).count(),
            },
            "ai": {
                "generations_this_month": AIRecipeUsage.objects.filter(
                    period_start__gte=month_start,
                ).aggregate(total=Sum("generations_used"))["total"] or 0,
            },
        })


def _user_row(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "name": f"{user.first_name} {user.last_name}".strip(),
        "date_joined": user.date_joined,
        "last_login": user.last_login,
        "is_active": user.is_active,
        "is_staff": user.is_staff,
        "email_verified": user.email_verified_at is not None,
        "premium": user_has_premium(user),
        "recipes": user.recipe_count,
        "recipes_with_image": user.image_count,
        "community_posts": user.post_count,
    }


class StaffUserListAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        User = get_user_model()
        query = (request.query_params.get("q") or "").strip()
        users = User.objects.all()
        if query:
            users = users.filter(
                Q(email__icontains=query)
                | Q(username__icontains=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
            )
        users = users.annotate(
            recipe_count=Count(
                "recipes", filter=Q(recipes__is_community_snapshot=False), distinct=True,
            ),
            image_count=Count(
                "recipes",
                filter=Q(recipes__is_community_snapshot=False) & ~Q(recipes__image_key=""),
                distinct=True,
            ),
            post_count=Count("community_posts", distinct=True),
        ).order_by("-date_joined")
        total = users.count()
        return Response({
            "count": total,
            "results": [_user_row(user) for user in users[:PAGE_SIZE]],
        })


class StaffUserActiveAPIView(APIView):
    """Konto sperren oder wieder freigeben."""

    permission_classes = [IsAdminUser]

    def post(self, request, user_id):
        User = get_user_model()
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            return Response({"detail": "Nutzer nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        if user.pk == request.user.pk or user.is_staff:
            return Response(
                {"detail": "Verwaltungskonten können hier nicht gesperrt werden."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        is_active = request.data.get("is_active")
        if not isinstance(is_active, bool):
            return Response({"detail": "is_active muss true oder false sein."}, status=status.HTTP_400_BAD_REQUEST)
        user.is_active = is_active
        user.save(update_fields=["is_active"])
        return Response({"id": user.id, "is_active": user.is_active})


class StaffUserCommunityAPIView(APIView):
    """Alle Community-Beiträge und Kommentare eines Nutzers entfernen (Spam)."""

    permission_classes = [IsAdminUser]

    @transaction.atomic
    def delete(self, request, user_id):
        posts = list(CommunityPost.objects.filter(author_id=user_id))
        for post in posts:
            delete_post_snapshot(post)
        comments_deleted, _ = CommunityComment.objects.filter(author_id=user_id).delete()
        return Response({"posts_deleted": len(posts), "comments_deleted": comments_deleted})


def _post_row(post):
    return {
        "id": post.id,
        "title": post.title,
        "post_type": post.post_type,
        "content": (post.content or "")[:300],
        "author": {"id": post.author_id, "name": post.author.first_name or post.author.username,
                   "email": post.author.email},
        "created_at": post.created_at,
        "open_reports": post.open_reports,
    }


class StaffPostListAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        posts = CommunityPost.objects.select_related("author").annotate(
            open_reports=Count("reports", filter=Q(reports__status__in=["open", "reviewing"])),
        )
        if query:
            posts = posts.filter(
                Q(title__icontains=query)
                | Q(content__icontains=query)
                | Q(author__email__icontains=query)
            )
        if request.query_params.get("reported") in {"1", "true"}:
            posts = posts.filter(open_reports__gt=0)
        posts = posts.order_by("-open_reports", "-created_at")
        return Response({
            "count": posts.count(),
            "results": [_post_row(post) for post in posts[:PAGE_SIZE]],
        })


class StaffPostDetailAPIView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def delete(self, request, post_id):
        post = CommunityPost.objects.filter(pk=post_id).first()
        if post is None:
            return Response({"detail": "Beitrag nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        delete_post_snapshot(post)
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffCommentListAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        comments = CommunityComment.objects.select_related("author", "post")
        if query:
            comments = comments.filter(
                Q(content__icontains=query) | Q(author__email__icontains=query)
            )
        comments = comments.order_by("-created_at")
        return Response({
            "count": comments.count(),
            "results": [
                {
                    "id": comment.id,
                    "content": comment.content[:300],
                    "post": {"id": comment.post_id, "title": comment.post.title},
                    "author": {"id": comment.author_id,
                               "name": comment.author.first_name or comment.author.username,
                               "email": comment.author.email},
                    "created_at": comment.created_at,
                }
                for comment in comments[:PAGE_SIZE]
            ],
        })


class StaffCommentDetailAPIView(APIView):
    permission_classes = [IsAdminUser]

    def delete(self, request, comment_id):
        deleted, _ = CommunityComment.objects.filter(pk=comment_id).delete()
        if not deleted:
            return Response({"detail": "Kommentar nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffReportListAPIView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        state = request.query_params.get("status") or "open"
        reports = CommunityReport.objects.select_related("post", "reporter")
        if state != "all":
            reports = reports.filter(status=state)
        reports = reports.order_by("-created_at")
        return Response({
            "count": reports.count(),
            "results": [
                {
                    "id": report.id,
                    "status": report.status,
                    "reason": report.get_reason_display(),
                    "details": report.details,
                    "post": {"id": report.post_id, "title": report.post.title},
                    "reporter": report.reporter.email,
                    "created_at": report.created_at,
                }
                for report in reports[:PAGE_SIZE]
            ],
        })


class StaffReportDetailAPIView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, report_id):
        report = CommunityReport.objects.filter(pk=report_id).first()
        if report is None:
            return Response({"detail": "Meldung nicht gefunden."}, status=status.HTTP_404_NOT_FOUND)
        new_status = request.data.get("status")
        allowed = {choice for choice, _label in CommunityReport.STATUS_CHOICES}
        if new_status not in allowed:
            return Response({"detail": "Unbekannter Status."}, status=status.HTTP_400_BAD_REQUEST)
        report.status = new_status
        report.moderator_note = str(request.data.get("moderator_note") or report.moderator_note)[:2000]
        report.save(update_fields=["status", "moderator_note", "updated_at"])
        return Response({"id": report.id, "status": report.status})
