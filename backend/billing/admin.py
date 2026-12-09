from django.contrib import admin

from .models import BillingAccount, BillingEvent, CancellationRequest


@admin.register(BillingAccount)
class BillingAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "premium_until", "will_renew", "store", "environment", "synced_at")
    list_filter = ("store", "environment", "will_renew")
    search_fields = ("user__email", "user__username", "customer_id")
    readonly_fields = ("customer_id", "synced_at", "updated_at")


@admin.register(BillingEvent)
class BillingEventAdmin(admin.ModelAdmin):
    list_display = ("received_at", "event_type", "environment", "app_user_id", "result")
    list_filter = ("event_type", "environment", "result")
    search_fields = ("event_id", "app_user_id")
    readonly_fields = [field.name for field in BillingEvent._meta.fields]


@admin.register(CancellationRequest)
class CancellationRequestAdmin(admin.ModelAdmin):
    list_display = ("created_at", "kind", "email", "contract", "status", "effective_at", "detail")
    list_filter = ("kind", "status", "cancellation_type")
    search_fields = ("email", "name")
    readonly_fields = ("created_at",)
