from django.urls import path

from .views import (
    BillingManageUrlView,
    BillingStatusView,
    BillingSyncView,
    CancellationView,
    RevenueCatWebhookView,
)

urlpatterns = [
    path("status/", BillingStatusView.as_view(), name="billing-status"),
    path("sync/", BillingSyncView.as_view(), name="billing-sync"),
    path("manage-url/", BillingManageUrlView.as_view(), name="billing-manage-url"),
    path("cancellations/", CancellationView.as_view(), name="billing-cancellation"),
    path("revenuecat/webhook/", RevenueCatWebhookView.as_view(), name="billing-revenuecat-webhook"),
]
