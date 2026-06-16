import time
import threading
import requests
from django.conf import settings
from django.contrib import messages
from django.shortcuts import render, redirect
from decimal import Decimal, InvalidOperation
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
from django.utils import timezone
from django.http import JsonResponse
from django.forms import modelformset_factory
from django.urls import reverse

from .forms import WebsiteEnquiryForm
from .services import fetch_from_erp, post_to_erp
from .models import LocalWebsiteOrder, LocalWebsiteOrderItem

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def privacy_policy(request):
    return render(request, "privacy-policy.html")


def terms_conditions(request):
    return render(request, "terms-conditions.html")


def delivery_charges(request):
    return render(request, "delivery-charges.html")

def get_product_name(product):
    return (
        product.get("product_name")
        or product.get("name")
        or product.get("display_name")
        or ""
    )


def get_product_category(product):
    return (
        product.get("category_name")
        or product.get("category")
        or ""
    )


def is_dehydrated_product(product):
    name = get_product_name(product).lower()
    category = get_product_category(product).lower()
    description = str(product.get("description", "")).lower()

    dehydrated_keywords = [
        "dehydrated",
        "dried",
        "dry fruit",
        "dried fruit",
    ]

    combined_text = f"{name} {category} {description}"

    return any(keyword in combined_text for keyword in dehydrated_keywords)


def get_client_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")

    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()

    return request.META.get("REMOTE_ADDR")


# ============================================================
# HOME VIEW
# ============================================================

def home(request):
    settings_data = fetch_from_erp("settings/", default={})
    categories = fetch_from_erp("categories/", default=[])

    hero = fetch_from_erp("homepage/", default={}).get("hero", {})
    product_block = fetch_from_erp("homepage/", default={}).get("categories", {})
    about_summary = fetch_from_erp("homepage/", default={}).get("about", {})
    why_choose_us = fetch_from_erp("homepage/", default={}).get("why_choose_us", {})
    cta = fetch_from_erp("homepage/", default={}).get("cta", {})

    # NEW: fetch chosen products from ERP
    home_products_data = fetch_from_erp("home-products/", default={})

    print("HOME PRODUCTS DATA:", home_products_data)

    home_products = []
    home_product_section = {}

    if home_products_data and home_products_data.get("enabled") is True:
        home_products = home_products_data.get("products", [])

        home_product_section = {
            "section_title": home_products_data.get("section_title", "Chosen Products"),
            "section_subtitle": home_products_data.get("section_subtitle", ""),
        }

    return render(request, "index.html", {
        "settings": settings_data,
        "categories": categories,

        "hero": hero,
        "product_block": product_block,
        "about_summary": about_summary,
        "why_choose_us": why_choose_us,
        "cta": cta,

        # IMPORTANT
        "home_products": home_products,
        "home_product_section": home_product_section,

        # If API returns full image URL, keep this empty
        "erp_media_base_url": "",
    })

# ============================================================
# ABOUT VIEW
# ============================================================

def about(request):
    settings_data = fetch_from_erp("settings/", default={})
    pages = fetch_from_erp("pages/", default=[])

    return render(request, "about.html", {
        "settings": settings_data,
        "pages": pages,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


# ============================================================
# PRODUCTS VIEW
# ============================================================

def products(request):
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()

    params = {}

    if q:
        params["q"] = q

    if category:
        params["category"] = category

    settings_data = fetch_from_erp("settings/", default={})
    categories = fetch_from_erp("categories/", default=[])

    product_list = fetch_from_erp(
        "products/",
        default=[],
        params=params
    )

    selected_category_name = ""

    if category and categories:
        for cat in categories:
            if str(cat.get("id")) == str(category) or str(cat.get("name")) == str(category):
                selected_category_name = cat.get("name")
                break

    return render(request, "products.html", {
        "settings": settings_data,
        "categories": categories,
        "products": product_list,
        "q": q,
        "selected_category": category,
        "selected_category_name": selected_category_name,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


def product_detail(request, pk):
    settings_data = fetch_from_erp("settings/", default={})

    product = fetch_from_erp(
        f"products/{pk}/",
        default={}
    )

    related_products = []

    if product and product.get("website_category"):
        related_products = fetch_from_erp(
            "products/",
            default=[],
            params={"category": product.get("website_category")}
        )

        related_products = [
            item for item in related_products
            if item.get("id") != product.get("id")
        ][:4]

    return render(request, "product_detail.html", {
        "settings": settings_data,
        "product": product,
        "related_products": related_products,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })

# ============================================================
# CONTACT VIEW
# ============================================================

def contact(request):
    settings_data = fetch_from_erp("settings/", default={})

    if request.method == "POST":
        form = WebsiteEnquiryForm(request.POST)

        if form.is_valid():
            enquiry = form.save(commit=False)

            enquiry.ip_address = get_client_ip(request)
            enquiry.user_agent = request.META.get("HTTP_USER_AGENT", "")

            enquiry.save()

            payload = {
                "name": enquiry.full_name,
                "email": enquiry.email,
                "phone": enquiry.phone or "",
                "subject": enquiry.subject,
                "message": enquiry.message,
            }

            response = post_to_erp(
                "website-enquiries/",
                payload
            )

            if response and response.status_code in [200, 201]:
                enquiry.status = "sent_to_erp"
                enquiry.erp_error_message = ""
                enquiry.save(update_fields=[
                    "status",
                    "erp_error_message",
                ])

                messages.success(
                    request,
                    "Your enquiry has been submitted successfully."
                )

            else:
                enquiry.status = "failed"

                if response:
                    enquiry.erp_error_message = response.text
                else:
                    enquiry.erp_error_message = "ERP connection failed."

                enquiry.save(update_fields=[
                    "status",
                    "erp_error_message",
                ])

                messages.warning(
                    request,
                    "Your enquiry was saved, but ERP sync failed."
                )

            return redirect("contact")

        print("FORM ERRORS:", form.errors)
        messages.error(request, "Please check the form and try again.")

    else:
        form = WebsiteEnquiryForm()

    return render(request, "contact.html", {
        "settings": settings_data,
        "form": form,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


# ============================================================
# BLOG VIEWS
# ============================================================

def blog(request):
    settings_data = fetch_from_erp("settings/", default={})

    posts = fetch_from_erp(
        "blog-posts/",
        default=[]
    )

    return render(request, "blog.html", {
        "settings": settings_data,
        "posts": posts,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


def blog_detail(request, slug):
    settings_data = fetch_from_erp("settings/", default={})

    post = fetch_from_erp(
        f"blog-posts/{slug}/",
        default={}
    )

    return render(request, "blog_detail.html", {
        "settings": settings_data,
        "post": post,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


# ============================================================
# CUSTOM PAGE DETAIL VIEW
# ============================================================

def custom_page_detail(request, slug):
    settings_data = fetch_from_erp("settings/", default={})

    page = fetch_from_erp(
        f"pages/{slug}/",
        default={}
    )

    return render(request, "page_detail.html", {
        "settings": settings_data,
        "page": page,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })

# ============================================================
# CART HELPERS
# ============================================================

def get_cart(request):
    return request.session.get("cart", {})


def save_cart(request, cart):
    request.session["cart"] = cart
    request.session.modified = True


def build_cart_items(request):
    cart = get_cart(request)

    items = []
    subtotal = Decimal("0.00")

    for product_id, item in cart.items():
        quantity = int(item.get("quantity", 1))
        price = Decimal(str(item.get("price", "0.00")))
        line_total = price * quantity

        items.append({
            "id": int(product_id),
            "name": item.get("name", ""),
            "image": item.get("image", ""),
            "price": price,
            "quantity": quantity,
            "line_total": line_total,
        })

        subtotal += line_total

    return items, subtotal


# ============================================================
# CART VIEWS
# ============================================================

def add_to_cart(request, pk):
    product = fetch_from_erp(
        f"products/{pk}/",
        default={}
    )

    if not product:
        messages.error(request, "Product not found.")
        return redirect("products")

    # Get quantity from product detail page
    try:
        quantity = int(request.POST.get("quantity", 1))
    except (ValueError, TypeError):
        quantity = 1

    if quantity < 1:
        quantity = 1

    if quantity > 99:
        quantity = 99

    product_name = (
        product.get("display_name_final")
        or product.get("display_name")
        or product.get("name")
        or "Product"
    )

    product_price = (
        product.get("final_price")
        or product.get("base_price")
        or product.get("website_price")
        or "0.00"
    )

    product_image = (
        product.get("image_url")
        or product.get("main_image")
        or ""
    )

    # Important for courier charge calculation
    estimated_weight_kg = (
        product.get("estimated_weight_kg")
        or product.get("weight_kg")
        or "0.000"
    )

    inventory_product_id = None
    inventory_product = product.get("inventory_product")

    if inventory_product:
        if isinstance(inventory_product, dict):
            inventory_product_id = inventory_product.get("id")
        else:
            inventory_product_id = inventory_product

    # If your serializer sends inventory_product_id separately, use it as fallback
    if not inventory_product_id:
        inventory_product_id = product.get("inventory_product_id")

    cart = get_cart(request)
    product_key = str(pk)

    # If product already exists, increase quantity
    if product_key in cart:
        existing_qty = int(cart[product_key].get("quantity", 0))
        new_qty = existing_qty + quantity

        if new_qty > 99:
            new_qty = 99

        cart[product_key]["quantity"] = new_qty

        # Update product details in case ERP price/name/weight changed
        cart[product_key]["name"] = product_name
        cart[product_key]["price"] = str(product_price)
        cart[product_key]["image"] = product_image
        cart[product_key]["inventory_product_id"] = inventory_product_id
        cart[product_key]["sku"] = product.get("sku") or product.get("product_id") or ""

        # Important: update weight for existing cart item too
        cart[product_key]["estimated_weight_kg"] = str(estimated_weight_kg)

    else:
        cart[product_key] = {
            "product_id": pk,
            "website_product_id": pk,
            "inventory_product_id": inventory_product_id,

            "name": product_name,
            "price": str(product_price),
            "quantity": quantity,
            "image": product_image,
            "sku": product.get("sku") or product.get("product_id") or "",

            # Important for checkout courier calculation
            "estimated_weight_kg": str(estimated_weight_kg),
        }

    save_cart(request, cart)

    request.session.modified = True

    messages.success(request, f"{product_name} added to cart.")

    return redirect("cart")

def cart_view(request):
    settings_data = fetch_from_erp("settings/", default={})
    items, subtotal = build_cart_items(request)



    return render(request, "cart.html", {
        "settings": settings_data,
        "cart_items": items,
        "subtotal": subtotal,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


def update_cart(request):
    if request.method == "POST":
        cart = get_cart(request)

        for key, value in request.POST.items():
            if key.startswith("qty_"):
                product_id = key.replace("qty_", "")

                try:
                    quantity = int(value)
                except ValueError:
                    quantity = 1

                if product_id in cart:
                    if quantity > 0:
                        cart[product_id]["quantity"] = quantity
                    else:
                        del cart[product_id]

        save_cart(request, cart)
        messages.success(request, "Cart updated.")

    return redirect("cart")


def remove_from_cart(request, pk):
    cart = get_cart(request)
    product_key = str(pk)

    if product_key in cart:
        del cart[product_key]
        save_cart(request, cart)
        messages.success(request, "Product removed from cart.")

    return redirect("cart")


# ============================================================
# ERP SYNC HELPERS
# ============================================================

def post_to_erp(endpoint, payload=None, default=None):
    try:
        url = f"{settings.ERP_API_BASE_URL.rstrip('/')}/{endpoint.lstrip('/')}"

        start_time = time.time()

        response = requests.post(
            url,
            json=payload,
            timeout=(5, 25)
        )

        end_time = time.time()

        print("ERP POST URL:", url)
        print("ERP RESPONSE STATUS:", response.status_code)
        print("ERP RESPONSE TIME:", round(end_time - start_time, 2), "seconds")
        print("ERP RESPONSE TEXT:", response.text)

        return response

    except requests.exceptions.Timeout:
        print("ERP POST ERROR: Request timed out.")
        return default

    except requests.exceptions.RequestException as e:
        print("ERP POST ERROR:", e)
        return default

# ============================================================
# DELIVERY CHARGE API CALL TO ERP
# ============================================================

def safe_decimal(value, default="0.00"):
    try:
        if value in [None, ""]:
            return Decimal(default)
        return Decimal(str(value).replace(",", ""))
    except Exception:
        return Decimal(default)


def build_cart_items(request):
    cart = request.session.get("cart", {})

    items = []
    subtotal = Decimal("0.00")

    for product_id, item in cart.items():
        quantity = safe_decimal(item.get("quantity", "1"), "1")
        price = safe_decimal(item.get("price", "0.00"), "0.00")
        line_total = price * quantity

        estimated_weight_kg = safe_decimal(
            item.get("estimated_weight_kg")
            or item.get("weight_kg")
            or "0.000",
            "0.000"
        )

        line_weight_kg = estimated_weight_kg * quantity

        subtotal += line_total

        items.append({
            "id": item.get("id") or product_id,
            "product_id": product_id,
            "website_product_id": item.get("website_product_id") or product_id,
            "inventory_product_id": item.get("inventory_product_id"),

            "name": item.get("name", "Product"),
            "sku": item.get("sku", ""),
            "image": item.get("image", ""),

            "quantity": quantity,
            "price": price,
            "line_total": line_total,

            "estimated_weight_kg": estimated_weight_kg,
            "line_weight_kg": line_weight_kg,
        })

    return items, subtotal.quantize(Decimal("0.01"))


def calculate_cart_weight_kg(items):
    total_weight = Decimal("0.000")

    for item in items:
        quantity = safe_decimal(item.get("quantity", "1"), "1")

        estimated_weight_kg = safe_decimal(
            item.get("estimated_weight_kg")
            or "0.000",
            "0.000"
        )

        total_weight += estimated_weight_kg * quantity

    return total_weight.quantize(Decimal("0.001"))


def calculate_delivery_charge_from_erp(
    province,
    district,
    city,
    weight_kg,
    order_total,
    payment_method="COD",
):
    """
    Food Website calls ERP API:
    http://127.0.0.1:4000/api/website/calculate-delivery-charge/
    """

    payload = {
        "province": province or "",
        "district": district or "",
        "city": city or "",
        "weight_kg": str(weight_kg or "0.000"),
        "order_total": str(order_total or "0.00"),
        "payment_method": payment_method or "COD",
    }

    response = post_to_erp(
        "calculate-delivery-charge/",
        payload=payload,
        default=None
    )

    if response is None:
        return {
            "success": False,
            "message": "ERP delivery charge service unavailable.",
            "delivery_charge": Decimal("0.00"),
            "data": {},
        }

    try:
        data = response.json()
    except ValueError:
        return {
            "success": False,
            "message": "Invalid delivery charge response from ERP.",
            "delivery_charge": Decimal("0.00"),
            "data": {},
        }

    if response.status_code == 200 and data.get("success") is True:
        return {
            "success": True,
            "message": data.get("message", "Delivery charge calculated."),
            "delivery_charge": safe_decimal(data.get("delivery_charge", "0.00")),
            "final_total": safe_decimal(data.get("final_total", "0.00")),
            "actual_weight": data.get("actual_weight"),
            "chargeable_weight": data.get("chargeable_weight"),
            "data": data,
        }

    return {
        "success": False,
        "message": data.get("message", "Unable to calculate delivery charge."),
        "delivery_charge": Decimal("0.00"),
        "data": data,
    }

def sync_order_to_erp_background(local_order_id):
    try:
        order = LocalWebsiteOrder.objects.prefetch_related("items").get(id=local_order_id)

        items_payload = []

        for item in order.items.all():
            items_payload.append({
                "website_product_id": item.website_product_id,
                "inventory_product_id": item.inventory_product_id,
                "product_name": item.product_name,
                "sku": item.sku or "",
                "quantity": str(item.quantity),
                "unit_price": str(item.unit_price),
                "line_total": str(item.line_total),
            })

        payload = {
            "website_order_number": order.website_order_number,

            "customer": {
                "customer_name": order.customer_name,
                "phone": order.phone,
                "email": order.email or "",
                "billing_address": order.billing_address,
                "shipping_address": order.shipping_address,
                "city": order.city,
                "district": order.district or order.city,
                "province": order.province or "",
            },

            "items": items_payload,

            "subtotal": str(order.subtotal),
            "shipping_charge": str(order.shipping_charge),
            "discount_total": str(order.discount_total),
            "tax": str(order.tax),
            "total_amount": str(order.total_amount),

            "payment_method": order.payment_method,
            "internal_notes": order.internal_notes or "",
            "payment_reference": "",
            "payment_gateway_response": {},
        }

        response = post_to_erp(
            "website-orders/",
            payload=payload
        )

        if response is None:
            order.sync_status = "failed"
            order.erp_response = "No response from ERP."
            order.erp_status_code = None
            order.save(update_fields=[
                "sync_status",
                "erp_response",
                "erp_status_code",
            ])
            return

        order.erp_status_code = response.status_code
        order.erp_response = response.text

        try:
            result = response.json()
        except ValueError:
            result = {}

        if response.status_code in [200, 201] and result.get("success") is True:
            order.sync_status = "sent"
            order.synced_at = timezone.now()
        else:
            order.sync_status = "failed"

        order.save(update_fields=[
            "sync_status",
            "erp_response",
            "erp_status_code",
            "synced_at",
        ])

    except Exception as e:
        print("ERP BACKGROUND SYNC ERROR:", e)

        try:
            order = LocalWebsiteOrder.objects.get(id=local_order_id)
            order.sync_status = "failed"
            order.erp_response = f"Background sync error: {str(e)}"
            order.save(update_fields=[
                "sync_status",
                "erp_response",
            ])
        except Exception as inner_error:
            print("Could not update local order sync status:", inner_error)


# ============================================================
# CHECKOUT
# ============================================================

def checkout(request):
    settings_data = fetch_from_erp("settings/", default={})
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"

    items, subtotal = build_cart_items(request)

    print("CART SESSION:", request.session.get("cart", {}))
    print("BUILT ITEMS:", items)

    if not items:
        last_order = request.session.get("last_order")

        if request.method == "POST" and is_ajax and last_order:
            return JsonResponse({
                "success": True,
                "message": "Order already placed.",
                "redirect_url": reverse("order_success"),
            })

        if is_ajax:
            return JsonResponse({
                "success": False,
                "message": "Your cart is empty.",
                "redirect_url": reverse("cart"),
            }, status=400)

        messages.warning(request, "Your cart is empty.")
        return redirect("cart")

    # Calculate cart weight using estimated_weight_kg
    cart_weight_kg = calculate_cart_weight_kg(items)

    shipping_charge = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax = Decimal("0.00")
    total_amount = subtotal + shipping_charge - discount_total + tax

    if request.method == "POST":
        customer_name = request.POST.get("customer_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        address = request.POST.get("address", "").strip()

        province = request.POST.get("province", "").strip()
        district = request.POST.get("district", "").strip()
        city = request.POST.get("city", "").strip()

        note = request.POST.get("note", "").strip()
        payment_method = request.POST.get("payment_method", "COD").strip() or "COD"

        if not customer_name or not phone or not address or not district or not city:
            if is_ajax:
                return JsonResponse({
                    "success": False,
                    "message": "Please fill all required fields including district and city.",
                }, status=400)

            messages.error(request, "Please fill all required fields including district and city.")
            return redirect("checkout")

        # ------------------------------------------------------------
        # 1. Calculate delivery charge from ERP before saving order
        # ------------------------------------------------------------
        delivery_result = calculate_delivery_charge_from_erp(
            province=province,
            district=district,
            city=city,
            weight_kg=cart_weight_kg,
            order_total=subtotal,
            payment_method=payment_method,
        )

        if not delivery_result.get("success"):
            if is_ajax:
                return JsonResponse({
                    "success": False,
                    "message": delivery_result.get("message", "Delivery charge could not be calculated."),
                }, status=400)

            messages.error(
                request,
                delivery_result.get("message", "Delivery charge could not be calculated.")
            )
            return redirect("checkout")

        shipping_charge = delivery_result["delivery_charge"]
        delivery_charge_data = delivery_result.get("data", {})

        total_amount = subtotal + shipping_charge - discount_total + tax

        website_order_number = "WEB-" + timezone.now().strftime("%Y%m%d%H%M%S")

        # ------------------------------------------------------------
        # 2. Save order locally first
        # ------------------------------------------------------------
        local_order = LocalWebsiteOrder.objects.create(
            website_order_number=website_order_number,

            customer_name=customer_name,
            phone=phone,
            email=email,

            billing_address=address,
            shipping_address=address,

            city=city,
            district=district,
            province=province,

            subtotal=subtotal,
            shipping_charge=shipping_charge,
            discount_total=discount_total,
            tax=tax,
            total_amount=total_amount,

            payment_method=payment_method,
            internal_notes=note,
            sync_status="pending",
        )

        # ------------------------------------------------------------
        # 3. Save order items locally
        # ------------------------------------------------------------
        for item in items:
            website_product_id = (
                item.get("id")
                or item.get("product_id")
                or item.get("website_product_id")
            )

            LocalWebsiteOrderItem.objects.create(
                order=local_order,
                website_product_id=website_product_id,
                inventory_product_id=item.get("inventory_product_id"),
                product_name=item.get("name", ""),
                sku=item.get("sku", ""),
                quantity=safe_decimal(item.get("quantity", "1"), "1"),
                unit_price=safe_decimal(item.get("price", "0.00")),
                line_total=safe_decimal(item.get("line_total", "0.00")),
            )

        # ------------------------------------------------------------
        # 4. Save success data in session
        # ------------------------------------------------------------
        request.session["last_order"] = {
            "order_id": website_order_number,
            "customer_name": customer_name,
            "phone": phone,
            "subtotal": str(subtotal),
            "shipping_charge": str(shipping_charge),
            "total_amount": str(total_amount),
            "cart_weight_kg": str(cart_weight_kg),
            "district": district,
            "city": city,
            "sync_status": "pending",
            "delivery_charge_data": delivery_charge_data,
        }

        # ------------------------------------------------------------
        # 5. Clear cart immediately
        # ------------------------------------------------------------
        request.session["cart"] = {}
        request.session.modified = True

        # ------------------------------------------------------------
        # 6. Send order to ERP in background
        # ------------------------------------------------------------
        thread = threading.Thread(
            target=sync_order_to_erp_background,
            args=(local_order.id,)
        )
        thread.daemon = True
        thread.start()

        # ------------------------------------------------------------
        # 7. Return success immediately
        # ------------------------------------------------------------
        if is_ajax:
            return JsonResponse({
                "success": True,
                "message": "Order received successfully.",
                "redirect_url": reverse("order_success"),
            })

        messages.success(
            request,
            "Your order has been received successfully. Our team will contact you for Cash on Delivery confirmation."
        )

        return redirect("order_success")

    return render(request, "checkout.html", {
        "settings": settings_data,
        "cart_items": items,
        "subtotal": subtotal,
        "shipping_charge": shipping_charge,
        "total_amount": total_amount,
        "cart_weight_kg": cart_weight_kg,
        "erp_media_base_url": settings.ERP_BASE_URL,
    })


def order_success(request):
    settings_data = fetch_from_erp("settings/", default={})
    last_order = request.session.get("last_order", {})

    return render(request, "order_success.html", {
        "settings": settings_data,
        "order_id": last_order.get("order_id"),
        "customer_name": last_order.get("customer_name"),
        "phone": last_order.get("phone"),
        "subtotal": last_order.get("subtotal"),
    })

################ WEBSITE DELIVERY CHARGE API ##################

@csrf_protect
@require_POST
def website_delivery_charge_api(request):
    province = request.POST.get("province", "").strip()
    district = request.POST.get("district", "").strip()
    city = request.POST.get("city", "").strip()
    weight_kg = request.POST.get("weight_kg", "0.000").strip()
    order_total = request.POST.get("order_total", "0.00").strip()
    payment_method = request.POST.get("payment_method", "COD").strip() or "COD"

    if not district:
        return JsonResponse({
            "success": False,
            "message": "Please select your district.",
            "delivery_charge": "0.00",
            "final_total": order_total,
            "actual_weight": weight_kg,
            "chargeable_weight": weight_kg,
        }, status=400)

    order_total_decimal = safe_decimal(order_total, "0.00")
    weight_decimal = safe_decimal(weight_kg, "0.000")

    result = calculate_delivery_charge_from_erp(
        province=province,
        district=district,
        city=city,
        weight_kg=weight_decimal,
        order_total=order_total_decimal,
        payment_method=payment_method,
    )

    if result.get("success") is True:
        delivery_charge = result.get("delivery_charge", Decimal("0.00"))
        final_total = order_total_decimal + delivery_charge
        erp_data = result.get("data", {})

        return JsonResponse({
            "success": True,
            "message": result.get("message", "Delivery charge calculated."),
            "delivery_charge": str(delivery_charge),
            "final_total": str(final_total),
            "actual_weight": str(erp_data.get("actual_weight", weight_decimal)),
            "chargeable_weight": str(erp_data.get("chargeable_weight", weight_decimal)),
            "base_charge": str(erp_data.get("base_charge", "0.00")),
            "extra_charge": str(erp_data.get("extra_charge", "0.00")),
            "extra_kg_count": erp_data.get("extra_kg_count", 0),
            "matched_rate": erp_data.get("matched_rate", {}),
            "data": erp_data,
        })

    return JsonResponse({
        "success": False,
        "message": result.get("message", "Unable to calculate delivery charge."),
        "delivery_charge": "0.00",
        "final_total": str(order_total_decimal),
        "actual_weight": str(weight_decimal),
        "chargeable_weight": str(weight_decimal),
        "data": result.get("data", {}),
    }, status=400)