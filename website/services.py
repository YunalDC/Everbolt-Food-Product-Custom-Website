import requests
from django.conf import settings


def fetch_from_erp(endpoint, default=None, params=None):
    if default is None:
        default = []

    base_url = settings.ERP_API_BASE_URL.rstrip("/")
    endpoint = endpoint.lstrip("/")
    url = f"{base_url}/{endpoint}"

    try:
        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        print("ERP GET URL:", response.url)
        print("ERP GET STATUS:", response.status_code)

        if response.status_code == 200:
            return response.json()

        print("ERP GET ERROR:", response.status_code, response.text)
        return default

    except requests.RequestException as e:
        print("ERP CONNECTION ERROR:", e)
        return default


def post_to_erp(endpoint, payload):
    base_url = settings.ERP_API_BASE_URL.rstrip("/")
    endpoint = endpoint.lstrip("/")
    url = f"{base_url}/{endpoint}"

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=10
        )

        print("ERP POST URL:", url)
        print("ERP POST STATUS:", response.status_code)
        print("ERP POST BODY:", response.text)

        return response

    except requests.RequestException as e:
        print("ERP POST CONNECTION ERROR:", e)
        return None