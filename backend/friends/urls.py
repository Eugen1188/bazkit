from django.urls import path

from . import views


urlpatterns = [
    path("", views.FriendOverviewAPIView.as_view(), name="friends"),
    path("requests/", views.FriendRequestCreateAPIView.as_view(), name="friend-request-create"),
    path(
        "requests/<int:request_id>/<str:action>/",
        views.FriendRequestRespondAPIView.as_view(),
        name="friend-request-respond",
    ),
    path("users/<int:user_id>/", views.FriendDeleteAPIView.as_view(), name="friend-delete"),
    path("users/<int:user_id>/status/", views.FriendStatusAPIView.as_view(), name="friend-status"),
    path("notifications/", views.NotificationCountAPIView.as_view(), name="friend-notifications"),
    path("messages/", views.ConversationListAPIView.as_view(), name="friend-conversations"),
    path("messages/<int:user_id>/", views.ConversationAPIView.as_view(), name="friend-conversation"),
]
