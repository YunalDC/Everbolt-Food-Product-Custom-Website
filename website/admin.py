from django.contrib import admin
from .models import WebsiteEnquiry, LocalWebsiteOrder, LocalWebsiteOrderItem

@admin.register(WebsiteEnquiry)
class WebsiteEnquiryAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "full_name",
        "email",
        "phone",
        "subject",
        "status",
        "created_at",
        "erp_sent_at",
    )

    list_filter = (
        "status",
        "created_at",
        "erp_sent_at",
    )

    search_fields = (
        "full_name",
        "email",
        "phone",
        "subject",
        "message",
        "erp_reference",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
        "ip_address",
        "user_agent",
        "erp_sent_at",
        "erp_error_message",
    )

    ordering = ("-created_at",)

    fieldsets = (
        ("Customer Enquiry Details", {
            "fields": (
                "full_name",
                "email",
                "phone",
                "subject",
                "message",
            )
        }),

        ("ERP Sync Details", {
            "fields": (
                "status",
                "erp_reference",
                "erp_sent_at",
                "erp_error_message",
            )
        }),

        ("Tracking Details", {
            "fields": (
                "ip_address",
                "user_agent",
                "created_at",
                "updated_at",
            )
        }),
    )

class LocalWebsiteOrderItemInline(admin.TabularInline):
    model = LocalWebsiteOrderItem
    extra = 0


@admin.register(LocalWebsiteOrder)
class LocalWebsiteOrderAdmin(admin.ModelAdmin):
    list_display = (
        "website_order_number",
        "customer_name",
        "phone",
        "total_amount",
        "sync_status",
        "created_at",
        "synced_at",
    )

    list_filter = ("sync_status", "payment_method", "created_at")
    search_fields = (
        "website_order_number",
        "customer_name",
        "phone",
        "email",
    )

    inlines = [LocalWebsiteOrderItemInline]