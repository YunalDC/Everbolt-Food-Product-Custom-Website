from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.urls import reverse

############## WEBSITE ENQUIRY MODEL ########################
class WebsiteEnquiry(models.Model):
    ENQUIRY_STATUS_CHOICES = [
        ("new", "New"),
        ("sent_to_erp", "Sent to ERP"),
        ("failed", "Failed"),
        ("closed", "Closed"),
    ]

    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True, null=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()

    # ERP sync related fields
    status = models.CharField(
        max_length=20,
        choices=ENQUIRY_STATUS_CHOICES,
        default="new"
    )
    erp_reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="ERP enquiry/reference ID after syncing"
    )
    erp_sent_at = models.DateTimeField(blank=True, null=True)
    erp_error_message = models.TextField(blank=True, null=True)

    # Tracking fields
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Website Enquiry"
        verbose_name_plural = "Website Enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.subject}"

from django.db import models

############## WEBSITE LOCAL ORDER MODEL ########################
class LocalWebsiteOrder(models.Model):
    SYNC_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent to ERP"),
        ("failed", "Failed"),
    ]

    website_order_number = models.CharField(max_length=50, unique=True)

    customer_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=50)
    email = models.EmailField(blank=True, null=True)

    billing_address = models.TextField()
    shipping_address = models.TextField()
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100, blank=True, null=True)
    province = models.CharField(max_length=100, blank=True, null=True)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    shipping_charge = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    payment_method = models.CharField(max_length=50, default="COD")
    internal_notes = models.TextField(blank=True, null=True)

    sync_status = models.CharField(
        max_length=20,
        choices=SYNC_STATUS_CHOICES,
        default="pending"
    )

    erp_response = models.TextField(blank=True, null=True)
    erp_status_code = models.IntegerField(blank=True, null=True)
    synced_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.website_order_number


class LocalWebsiteOrderItem(models.Model):
    order = models.ForeignKey(
        LocalWebsiteOrder,
        related_name="items",
        on_delete=models.CASCADE
    )

    website_product_id = models.IntegerField(blank=True, null=True)
    inventory_product_id = models.IntegerField(blank=True, null=True)

    product_name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100, blank=True, null=True)

    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.product_name} - {self.quantity}"