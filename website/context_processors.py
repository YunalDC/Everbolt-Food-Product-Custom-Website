from .services import fetch_from_erp

def website_global_data(request):
    categories = fetch_from_erp("categories/", default=[])

    return {
        "erp_categories": categories,
    }


