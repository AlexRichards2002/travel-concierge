from __future__ import annotations

import json
import math
import os
import re
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv


# =========================================================
# Environment / keys
# =========================================================
def load_api_key_file() -> Optional[str]:
    candidate_names = ["api_keys.env", "api_keys.api", ".env"]
    for name in candidate_names:
        candidate = Path(__file__).with_name(name)
        if candidate.exists():
            load_dotenv(dotenv_path=candidate, override=True)
            return str(candidate)
    return None


LOADED_ENV_FILE = load_api_key_file()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
TRIPADVISOR_API_KEY = os.getenv("TRIPADVISOR_API_KEY")
FOURSQUARE_API_KEY = os.getenv("FOURSQUARE_API_KEY")
GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")

DEFAULT_TIMEOUT = 20
MAX_IMAGES_PER_CARD = 8
MAX_CARD_IMAGES = 5
MAX_HOTEL_RESULTS = 20
MAX_RESTAURANT_RESULTS = 20
MAX_ACTIVITY_RESULTS = 20
PROVIDER_MAX_WORKERS = int(os.getenv("PROVIDER_MAX_WORKERS", "10"))


# =========================================================
# Endpoints
# =========================================================
GOOGLE_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
GOOGLE_PLACE_PHOTO_URL_TEMPLATE = "https://places.googleapis.com/v1/{photo_name}/media"

FOURSQUARE_SEARCH_URL = "https://api.foursquare.com/v3/places/search"
FOURSQUARE_PHOTOS_URL = "https://api.foursquare.com/v3/places/{fsq_id}/photos"

TRIPADVISOR_SEARCH_URL = "https://api.content.tripadvisor.com/api/v1/location/search"
TRIPADVISOR_PHOTOS_URL = "https://api.content.tripadvisor.com/api/v1/location/{location_id}/photos"

GEOAPIFY_GEOCODE_URL = "https://api.geoapify.com/v1/geocode/search"
OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"


# =========================================================
# Generic helpers
# =========================================================
def safe_get(d: dict, path: List[str], default=None):
    current = d
    for key in path:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def first_nonempty(values: List[Optional[Any]]) -> Optional[Any]:
    for value in values:
        if value not in (None, "", [], {}):
            return value
    return None


def dedupe_keep_order(items: List[str]) -> List[str]:
    seen = set()
    out = []
    for item in items:
        if item and item not in seen:
            out.append(item)
            seen.add(item)
    return out



def run_parallel_tasks(task_map: Dict[str, Any], max_workers: int = PROVIDER_MAX_WORKERS) -> Dict[str, Any]:
    """Run independent API calls concurrently and return a dict of results.

    Each value in task_map must be a zero-argument callable. Failed calls return []
    so one provider cannot break the whole recommendation flow.
    """
    if not task_map:
        return {}

    results: Dict[str, Any] = {name: [] for name in task_map}
    workers = max(1, min(max_workers, len(task_map)))

    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_name = {executor.submit(fn): name for name, fn in task_map.items()}
        for future in as_completed(future_to_name):
            name = future_to_name[future]
            try:
                results[name] = future.result()
            except Exception:
                results[name] = []

    return results


def safe_request_get(url: str, **kwargs):
    try:
        response = requests.get(url, **kwargs)
        response.raise_for_status()
        return response
    except Exception:
        return None


def safe_request_post(url: str, **kwargs):
    try:
        response = requests.post(url, **kwargs)
        response.raise_for_status()
        return response
    except Exception:
        return None


def normalize_name(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(
        r"\b(hotel|resort|spa|suites|suite|inn|hostel|apartments|apartment|boutique|the|by|collection)\b",
        " ",
        text,
    )
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_address(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_name(a), normalize_name(b)).ratio()


def to_float(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except Exception:
        return None


def km_between(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    r = 6371.0
    lat1 = math.radians(a_lat)
    lon1 = math.radians(a_lon)
    lat2 = math.radians(b_lat)
    lon2 = math.radians(b_lon)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    x = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(x))


def extract_json_object(text: str) -> Optional[dict]:
    if not text:
        return None
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except Exception:
            return None
    return None


# =========================================================
# Geo helpers
# =========================================================
def geocode_destination(destination_text: str) -> Optional[Tuple[float, float, str]]:
    if not GEOAPIFY_API_KEY or not destination_text:
        return None

    response = safe_request_get(
        GEOAPIFY_GEOCODE_URL,
        params={"text": destination_text, "apiKey": GEOAPIFY_API_KEY, "limit": 1},
        timeout=DEFAULT_TIMEOUT,
    )
    if response is None:
        return None

    data = response.json()
    features = data.get("features", [])
    if not features:
        return None

    feature = features[0]
    lon, lat = feature.get("geometry", {}).get("coordinates", [None, None])
    return (lat, lon, safe_get(feature, ["properties", "formatted"], destination_text))


# =========================================================
# Google Places
# =========================================================
def google_headers(field_mask: str) -> Dict[str, str]:
    return {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": GOOGLE_API_KEY,
        "X-Goog-FieldMask": field_mask,
    }


def build_google_photo_urls(photo_names: List[str], max_height: int = 900) -> List[str]:
    urls = []
    if not GOOGLE_API_KEY:
        return urls
    for photo_name in photo_names[:MAX_IMAGES_PER_CARD]:
        urls.append(
            f"{GOOGLE_PLACE_PHOTO_URL_TEMPLATE.format(photo_name=photo_name)}"
            f"?maxHeightPx={max_height}&key={GOOGLE_API_KEY}"
        )
    return urls


def budget_to_google_price_levels(budget: str) -> Optional[List[str]]:
    mapping = {
        "$": ["PRICE_LEVEL_INEXPENSIVE", "PRICE_LEVEL_MODERATE"],
        "$$": ["PRICE_LEVEL_MODERATE", "PRICE_LEVEL_EXPENSIVE"],
        "$$$": ["PRICE_LEVEL_EXPENSIVE", "PRICE_LEVEL_VERY_EXPENSIVE"],
        "$$$$": ["PRICE_LEVEL_VERY_EXPENSIVE"],
    }
    return mapping.get(budget)


def google_text_search(
    query: str,
    max_results: int = 8,
    price_levels: Optional[List[str]] = None,
    debug: bool = False,
) -> List[dict]:
    if not GOOGLE_API_KEY:
        return []

    payload: Dict[str, Any] = {
        "textQuery": query,
        "maxResultCount": max_results,
    }
    if price_levels:
        payload["priceLevels"] = price_levels

    field_mask = ",".join(
        [
            "places.id",
            "places.displayName",
            "places.formattedAddress",
            "places.shortFormattedAddress",
            "places.primaryType",
            "places.types",
            "places.rating",
            "places.userRatingCount",
            "places.websiteUri",
            "places.googleMapsUri",
            "places.location",
            "places.photos",
            "places.priceLevel",
            "places.priceRange",
        ]
    )

    response = safe_request_post(
        GOOGLE_TEXT_SEARCH_URL,
        headers=google_headers(field_mask),
        json=payload,
        timeout=DEFAULT_TIMEOUT,
    )
    if response is None:
        return []

    data = response.json()
    results = []
    for place in data.get("places", []):
        photos = place.get("photos", [])
        photo_names = [p["name"] for p in photos if "name" in p][:MAX_IMAGES_PER_CARD]
        lat = safe_get(place, ["location", "latitude"])
        lon = safe_get(place, ["location", "longitude"])

        results.append(
            {
                "source": "google_places",
                "provider_rank": 1,
                "id": place.get("id"),
                "title": safe_get(place, ["displayName", "text"]),
                "address": place.get("formattedAddress"),
                "short_address": place.get("shortFormattedAddress"),
                "rating": to_float(place.get("rating")),
                "review_count": place.get("userRatingCount"),
                "website": place.get("websiteUri"),
                "google_maps_uri": place.get("googleMapsUri"),
                "latitude": to_float(lat),
                "longitude": to_float(lon),
                "types": place.get("types", []),
                "price_level": place.get("priceLevel"),
                "price_range": place.get("priceRange"),
                "image_urls": build_google_photo_urls(photo_names) if photo_names else [],
                "raw": place,
            }
        )
    return results


# =========================================================
# Foursquare
# =========================================================
def foursquare_headers() -> Dict[str, str]:
    return {
        "Authorization": FOURSQUARE_API_KEY,
        "Accept": "application/json",
    }


def foursquare_photo_urls(fsq_id: Optional[str]) -> List[str]:
    if not FOURSQUARE_API_KEY or not fsq_id:
        return []

    photos_resp = safe_request_get(
        FOURSQUARE_PHOTOS_URL.format(fsq_id=fsq_id),
        headers=foursquare_headers(),
        timeout=DEFAULT_TIMEOUT,
    )
    if photos_resp is None:
        return []

    image_urls: List[str] = []
    for photo in photos_resp.json()[:MAX_IMAGES_PER_CARD]:
        prefix = photo.get("prefix", "")
        suffix = photo.get("suffix", "")
        if prefix and suffix:
            image_urls.append(f"{prefix}original{suffix}")
    return image_urls


def foursquare_search(query: str, near: str, limit: int = 8, debug: bool = False) -> List[dict]:
    if not FOURSQUARE_API_KEY:
        return []

    response = safe_request_get(
        FOURSQUARE_SEARCH_URL,
        headers=foursquare_headers(),
        params={"query": query, "near": near, "limit": limit},
        timeout=DEFAULT_TIMEOUT,
    )
    if response is None:
        return []

    places = response.json().get("results", [])
    photo_tasks = {
        place.get("fsq_id"): (lambda fsq_id=place.get("fsq_id"): foursquare_photo_urls(fsq_id))
        for place in places
        if place.get("fsq_id")
    }
    photos_by_id = run_parallel_tasks(photo_tasks, max_workers=PROVIDER_MAX_WORKERS) if photo_tasks else {}

    results = []
    for place in places:
        fsq_id = place.get("fsq_id")
        results.append(
            {
                "source": "foursquare",
                "provider_rank": 3,
                "id": fsq_id,
                "title": place.get("name"),
                "address": safe_get(place, ["location", "formatted_address"]),
                "rating": to_float(place.get("rating")),
                "review_count": safe_get(place, ["stats", "total_ratings"]),
                "website": place.get("website"),
                "latitude": to_float(safe_get(place, ["geocodes", "main", "latitude"])),
                "longitude": to_float(safe_get(place, ["geocodes", "main", "longitude"])),
                "types": [c.get("name") for c in place.get("categories", [])],
                "price_level": place.get("price"),
                "image_urls": photos_by_id.get(fsq_id, []),
                "raw": place,
            }
        )
    return results

# =========================================================
# Tripadvisor
# =========================================================
def tripadvisor_photo_urls(location_id: Optional[str]) -> List[str]:
    if not TRIPADVISOR_API_KEY or not location_id:
        return []

    photos_resp = safe_request_get(
        TRIPADVISOR_PHOTOS_URL.format(location_id=location_id),
        params={"key": TRIPADVISOR_API_KEY, "language": "en"},
        timeout=DEFAULT_TIMEOUT,
    )
    if photos_resp is None:
        return []

    image_urls: List[str] = []
    for photo in photos_resp.json().get("data", [])[:MAX_IMAGES_PER_CARD]:
        image_url = first_nonempty(
            [
                safe_get(photo, ["images", "large", "url"]),
                safe_get(photo, ["images", "original", "url"]),
                safe_get(photo, ["images", "medium", "url"]),
            ]
        )
        if image_url:
            image_urls.append(image_url)
    return image_urls


def tripadvisor_search(
    query: str,
    search_query: Optional[str] = None,
    category: Optional[str] = None,
    debug: bool = False,
) -> List[dict]:
    if not TRIPADVISOR_API_KEY:
        return []

    params = {
        "searchQuery": search_query or query,
        "key": TRIPADVISOR_API_KEY,
        "language": "en",
    }
    if category:
        params["category"] = category

    response = safe_request_get(
        TRIPADVISOR_SEARCH_URL,
        params=params,
        timeout=DEFAULT_TIMEOUT,
    )
    if response is None:
        return []

    places = response.json().get("data", [])[:MAX_HOTEL_RESULTS]
    photo_tasks = {
        place.get("location_id"): (lambda location_id=place.get("location_id"): tripadvisor_photo_urls(location_id))
        for place in places
        if place.get("location_id")
    }
    photos_by_id = run_parallel_tasks(photo_tasks, max_workers=PROVIDER_MAX_WORKERS) if photo_tasks else {}

    results = []
    for place in places:
        location_id = place.get("location_id")
        results.append(
            {
                "source": "tripadvisor",
                "provider_rank": 2,
                "id": location_id,
                "title": place.get("name"),
                "address": safe_get(place, ["address_obj", "address_string"]),
                "rating": to_float(place.get("rating")),
                "review_count": place.get("num_reviews"),
                "website": first_nonempty([place.get("web_url"), place.get("website")]),
                "latitude": to_float(place.get("latitude")),
                "longitude": to_float(place.get("longitude")),
                "price_level": place.get("price_level"),
                "types": [place.get("category", {}).get("name")] if place.get("category") else [],
                "image_urls": photos_by_id.get(location_id, []),
                "raw": place,
            }
        )
    return results

# =========================================================
# Query builders
# =========================================================
def build_accommodation_query(preferences: Dict[str, str], destination_text: str, user_extra_prompt: str = "") -> str:
    accommodation = preferences.get("accommodation_type", "")
    goal = preferences.get("main_goal", "")
    budget = preferences.get("budget", "")
    parts = []

    if accommodation == "Luxury hotels":
        parts.append("luxury hotel")
    elif accommodation == "Boutique hotels":
        parts.append("boutique hotel")
    elif accommodation == "Resorts":
        parts.append("resort")
    elif accommodation == "Rentals":
        parts.append("aparthotel vacation stay")
    elif accommodation == "Hostels":
        parts.append("hostel")
    else:
        parts.append("hotel")

    if goal == "Culture":
        parts.append("historic center")
    elif goal == "Nature":
        parts.append("scenic")
    elif goal == "Relaxation":
        parts.append("spa quiet")
    elif goal == "Adventure":
        parts.append("central access")
    elif goal == "Sports":
        parts.append("well-connected")

    if budget == "$":
        parts.append("budget")
    elif budget == "$$$":
        parts.append("premium")
    elif budget == "$$$$":
        parts.append("high end")

    parts.append(destination_text)
    if user_extra_prompt:
        cleaned_prompt = re.sub(r"\s+", " ", user_extra_prompt).strip()
        if cleaned_prompt:
            parts.append(cleaned_prompt)
    return " ".join([p for p in parts if p]).strip()


def build_activity_query(preferences: Dict[str, str], destination_text: str) -> str:
    goal = preferences.get("main_goal", "")
    if goal == "Culture":
        return f"museums landmarks attractions in {destination_text}"
    if goal == "Nature":
        return f"nature parks scenic viewpoints in {destination_text}"
    if goal == "Adventure":
        return f"outdoor adventure activities in {destination_text}"
    if goal == "Relaxation":
        return f"relaxing scenic attractions in {destination_text}"
    if goal == "Sports":
        return f"sports activities in {destination_text}"
    return f"top attractions in {destination_text}"


def build_food_query(preferences: Dict[str, str], destination_text: str) -> str:
    food_interest = preferences.get("food_interest", "")
    nightlife = preferences.get("nightlife", "")
    if food_interest == "Fine dining":
        return f"fine dining in {destination_text}"
    if food_interest == "Local authentic restaurants":
        return f"local authentic restaurants in {destination_text}"
    if food_interest == "Street food and casual eats":
        return f"street food casual eats in {destination_text}"
    if food_interest == "Cafés and bakeries":
        return f"cafes bakeries in {destination_text}"
    if nightlife == "Cocktail bars and lounges":
        return f"cocktail bars lounges in {destination_text}"
    if nightlife == "Live music and shows":
        return f"live music nightlife in {destination_text}"
    if nightlife == "Clubs and nightlife":
        return f"clubs nightlife in {destination_text}"
    return f"best food in {destination_text}"


# =========================================================
# Shared search helpers for feedback cards
# =========================================================
def collect_images_from_results(results: List[dict], max_images: int = MAX_IMAGES_PER_CARD) -> List[str]:
    urls: List[str] = []
    for item in results:
        urls.extend(item.get("image_urls", []))
    return dedupe_keep_order(urls)[:max_images]


def choose_best_result(results: List[dict]) -> Optional[dict]:
    if not results:
        return None
    return sorted(
        results,
        key=lambda r: (
            len(r.get("image_urls", [])) > 0,
            len(r.get("image_urls", [])),
            (r.get("rating") is not None),
            float(r.get("rating") or 0),
            -int(r.get("provider_rank", 999)),
        ),
        reverse=True,
    )[0]


def get_best_result_bundle(
    query: str,
    destination_text: str,
    use_tripadvisor_category: Optional[str] = None,
    debug: bool = False,
) -> Optional[dict]:
    provider_results = run_parallel_tasks(
        {
            "google": lambda: google_text_search(query, max_results=5, debug=debug),
            "tripadvisor": lambda: tripadvisor_search(
                query=query,
                search_query=query,
                category=use_tripadvisor_category,
                debug=debug,
            ),
            "foursquare": lambda: foursquare_search(query=query, near=destination_text, limit=5, debug=debug),
        }
    )

    provider_bundles = []

    google_results = provider_results.get("google", [])
    if google_results:
        best_google = choose_best_result(google_results)
        google_images = collect_images_from_results(google_results)
        provider_bundles.append(
            {
                "title": best_google.get("title"),
                "address": best_google.get("address"),
                "source": "google_places",
                "image_urls": google_images,
                "raw_results": google_results,
                "has_images": len(google_images) > 0,
                "provider_rank": 1,
            }
        )

    tripadvisor_results = provider_results.get("tripadvisor", [])
    if tripadvisor_results:
        best_ta = choose_best_result(tripadvisor_results)
        ta_images = collect_images_from_results(tripadvisor_results)
        provider_bundles.append(
            {
                "title": best_ta.get("title"),
                "address": best_ta.get("address"),
                "source": "tripadvisor",
                "image_urls": ta_images,
                "raw_results": tripadvisor_results,
                "has_images": len(ta_images) > 0,
                "provider_rank": 2,
            }
        )

    foursquare_results = provider_results.get("foursquare", [])
    if foursquare_results:
        best_fsq = choose_best_result(foursquare_results)
        fsq_images = collect_images_from_results(foursquare_results)
        provider_bundles.append(
            {
                "title": best_fsq.get("title"),
                "address": best_fsq.get("address"),
                "source": "foursquare",
                "image_urls": fsq_images,
                "raw_results": foursquare_results,
                "has_images": len(fsq_images) > 0,
                "provider_rank": 3,
            }
        )

    if not provider_bundles:
        return None

    provider_bundles.sort(
        key=lambda b: (b["has_images"], len(b["image_urls"]), -b["provider_rank"]),
        reverse=True,
    )
    return provider_bundles[0]

# =========================================================
# Accommodation scoring + merging
# =========================================================
def normalize_price_bucket(value: Any) -> Optional[int]:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        ivalue = int(value)
        if 1 <= ivalue <= 4:
            return ivalue
    text = str(value).upper().strip()
    mapping = {
        "PRICE_LEVEL_FREE": 0,
        "PRICE_LEVEL_INEXPENSIVE": 1,
        "PRICE_LEVEL_MODERATE": 2,
        "PRICE_LEVEL_EXPENSIVE": 3,
        "PRICE_LEVEL_VERY_EXPENSIVE": 4,
        "$": 1,
        "$$": 2,
        "$$$": 3,
        "$$$$": 4,
    }
    if text in mapping:
        return mapping[text]
    dollar_count = text.count("$")
    if dollar_count:
        return min(max(dollar_count, 1), 4)
    return None


def nights_from_trip_brief(trip_brief: Dict[str, Any]) -> int:
    if not trip_brief:
        return 1
    if trip_brief.get("destination_text") is not None and trip_brief.get("fixed_start_date") and trip_brief.get("fixed_end_date"):
        start = trip_brief.get("fixed_start_date")
        end = trip_brief.get("fixed_end_date")
        if start and end:
            try:
                nights = (end - start).days
                return max(1, nights or int(trip_brief.get("trip_length_days", 1)))
            except Exception:
                pass
    return max(1, int(trip_brief.get("trip_length_days", 1)))


def estimate_price_range_from_bucket(
    bucket: Optional[int],
    nights: int,
    preferences: Dict[str, str],
) -> Tuple[Optional[int], Optional[int], str, Optional[int], Optional[int], str]:
    fallback_budget_bucket = {
        "$": 1,
        "$$": 2,
        "$$$": 3,
        "$$$$": 4,
    }.get(preferences.get("budget", "$$"), 2)

    bucket = bucket or fallback_budget_bucket
    nightly_ranges = {
        1: (60, 140),
        2: (140, 260),
        3: (260, 480),
        4: (480, 900),
    }
    low_night, high_night = nightly_ranges.get(bucket, nightly_ranges[2])
    low_total = int(low_night * nights)
    high_total = int(high_night * nights)
    total_label = f"Est. USD ${low_total:,}–${high_total:,} total"
    nightly_label = f"Est. USD ${low_night:,}–${high_night:,} per night"
    return low_total, high_total, total_label, low_night, high_night, nightly_label


def format_distance_km(distance_km: Optional[float]) -> str:
    if distance_km is None:
        return "Not available"
    return f"{distance_km:.1f} km"


def extract_town_label(short_address: Optional[str], address: Optional[str], destination_text: str) -> str:
    destination_text = (destination_text or "").strip()
    candidates: List[str] = []

    for raw in [short_address, address]:
        if not raw:
            continue
        parts = [p.strip() for p in str(raw).split(",") if p.strip()]
        candidates.extend(parts)

    cleaned: List[str] = []
    for part in candidates:
        part = re.sub(r"\b\d{4,6}\b", "", part).strip()
        part = re.sub(r"\s+", " ", part)
        if part and part.lower() not in {"united states", "usa", "united kingdom", "uk", "france", "spain", "italy"}:
            cleaned.append(part)

    if destination_text:
        for part in cleaned:
            if destination_text.lower() in part.lower() or part.lower() in destination_text.lower():
                return destination_text

    if len(cleaned) >= 2:
        return cleaned[-2]
    if cleaned:
        return cleaned[-1]
    return destination_text or "Not available"


def merge_candidate_into_group(group: Dict[str, Any], candidate: Dict[str, Any]) -> None:
    group["source_details"][candidate["source"]] = candidate
    group["sources"] = sorted(set(group.get("sources", []) + [candidate["source"]]))
    group["image_urls"] = dedupe_keep_order(group.get("image_urls", []) + candidate.get("image_urls", []))[:MAX_IMAGES_PER_CARD]

    for field in ["title", "address", "short_address", "website", "google_maps_uri"]:
        if not group.get(field) and candidate.get(field):
            group[field] = candidate.get(field)

    for field in ["latitude", "longitude", "rating", "review_count"]:
        current = group.get(field)
        incoming = candidate.get(field)
        if incoming not in (None, ""):
            if current in (None, ""):
                group[field] = incoming
            elif field == "rating" and float(incoming or 0) > float(current or 0):
                group[field] = incoming
            elif field == "review_count" and int(incoming or 0) > int(current or 0):
                group[field] = incoming

    bucket = normalize_price_bucket(candidate.get("price_level"))
    if bucket and not group.get("price_bucket"):
        group["price_bucket"] = bucket
    elif bucket and group.get("price_bucket"):
        group["price_bucket"] = int(round((group["price_bucket"] + bucket) / 2))
    if not group.get("price_range") and candidate.get("price_range"):
        group["price_range"] = candidate.get("price_range")



def merge_hotel_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    groups: List[Dict[str, Any]] = []
    for candidate in candidates:
        title = candidate.get("title") or ""
        address = candidate.get("address") or ""
        matched_group = None
        for group in groups:
            title_sim = similarity(title, group.get("title") or "")
            addr_sim = similarity(address, group.get("address") or "") if address and group.get("address") else 0
            if title_sim >= 0.78 or (title_sim >= 0.62 and addr_sim >= 0.65) or (normalize_address(address) and normalize_address(address) == normalize_address(group.get("address") or "")):
                matched_group = group
                break

        if matched_group is None:
            groups.append(
                {
                    "hotel_id": f"hotel_{len(groups) + 1}",
                    "title": candidate.get("title"),
                    "address": candidate.get("address"),
                    "short_address": candidate.get("short_address"),
                    "website": candidate.get("website"),
                    "google_maps_uri": candidate.get("google_maps_uri"),
                    "latitude": candidate.get("latitude"),
                    "longitude": candidate.get("longitude"),
                    "rating": candidate.get("rating"),
                    "review_count": candidate.get("review_count"),
                    "price_bucket": normalize_price_bucket(candidate.get("price_level")),
                    "image_urls": dedupe_keep_order(candidate.get("image_urls", []))[:MAX_IMAGES_PER_CARD],
                    "sources": [candidate["source"]],
                    "source_details": {candidate["source"]: candidate},
                    "raw_name": candidate.get("title"),
                }
            )
        else:
            merge_candidate_into_group(matched_group, candidate)

    return groups


def accommodation_fit_bonus(hotel: Dict[str, Any], preferences: Dict[str, str]) -> float:
    title = normalize_name(hotel.get("title", ""))
    address = normalize_address(hotel.get("address", ""))
    text = f"{title} {address}"
    preferred = preferences.get("accommodation_type", "No preference")
    goal = preferences.get("main_goal", "")
    bonus = 0.0

    if preferred == "Boutique hotels" and any(word in text for word in ["boutique", "design", "historic"]):
        bonus += 0.8
    elif preferred == "Luxury hotels" and any(word in text for word in ["luxury", "grand", "palace", "collection", "five star"]):
        bonus += 0.8
    elif preferred == "Resorts" and "resort" in text:
        bonus += 0.8
    elif preferred == "Hostels" and "hostel" in text:
        bonus += 0.8
    elif preferred == "Rentals" and any(word in text for word in ["apartment", "apart", "residence", "stay"]):
        bonus += 0.6

    if goal == "Culture" and any(word in text for word in ["historic", "old town", "center", "centre"]):
        bonus += 0.25
    if goal == "Relaxation" and any(word in text for word in ["spa", "wellness", "quiet"]):
        bonus += 0.25
    if goal == "Nature" and any(word in text for word in ["garden", "park", "view", "scenic"]):
        bonus += 0.25
    return bonus


def rule_score_hotel(hotel: Dict[str, Any], preferences: Dict[str, str], centre: Optional[Tuple[float, float, str]], nights: int) -> float:
    rating = float(hotel.get("rating") or 0)
    review_count = int(hotel.get("review_count") or 0)
    images = len(hotel.get("image_urls", []))
    target_bucket = {"$": 1, "$$": 2, "$$$": 3, "$$$$": 4}.get(preferences.get("budget", "$$"), 2)
    bucket = hotel.get("price_bucket") or target_bucket

    if centre and hotel.get("latitude") is not None and hotel.get("longitude") is not None:
        distance_km = km_between(centre[0], centre[1], hotel["latitude"], hotel["longitude"])
    else:
        distance_km = None
    hotel["distance_from_center_km"] = distance_km
    hotel["distance_from_center_label"] = format_distance_km(distance_km)

    price_gap = abs(bucket - target_bucket)
    distance_penalty = 0.0
    goal = preferences.get("main_goal", "Culture")
    if distance_km is not None:
        if goal in {"Culture", "Sports", "Adventure"}:
            distance_penalty = min(distance_km, 8.0) * 0.18
        elif goal == "Relaxation":
            distance_penalty = min(distance_km, 8.0) * 0.08
        else:
            distance_penalty = min(distance_km, 8.0) * 0.12

    score = 0.0
    score += rating * 1.35
    score += min(math.log1p(max(review_count, 0)), 7.0) * 0.45
    score += min(images, 6) * 0.18
    score += max(0, 1.2 - 0.4 * price_gap)
    score += accommodation_fit_bonus(hotel, preferences)
    score -= distance_penalty
    return round(score, 4)


# =========================================================
# OpenAI reranking
# =========================================================
def call_openai_json(system_prompt: str, user_prompt: str) -> Optional[dict]:
    if not OPENAI_API_KEY:
        return None

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": OPENAI_MODEL,
        "input": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }

    response = safe_request_post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=45)
    if response is not None:
        data = response.json()
        text = first_nonempty(
            [
                data.get("output_text"),
                safe_get(data, ["output", 0, "content", 0, "text"]),
            ]
        )
        parsed = extract_json_object(text or "")
        if parsed is not None:
            return parsed

    # Fallback for older setups
    fallback_payload = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    fallback = safe_request_post(OPENAI_CHAT_COMPLETIONS_URL, headers=headers, json=fallback_payload, timeout=45)
    if fallback is None:
        return None
    data = fallback.json()
    text = safe_get(data, ["choices", 0, "message", "content"], "")
    return extract_json_object(text or "")


def rerank_hotels_with_openai(
    hotels: List[Dict[str, Any]],
    preferences: Dict[str, str],
    destination_text: str,
    nights: int,
    user_extra_prompt: str = "",
) -> List[Dict[str, Any]]:
    if not OPENAI_API_KEY or len(hotels) <= 1:
        for hotel in hotels:
            hotel["llm_reason"] = hotel.get("rule_reason", "Strong factual match for this trip.")
        return hotels

    candidates = []
    for hotel in hotels:
        candidates.append(
            {
                "hotel_id": hotel["hotel_id"],
                "name": hotel.get("title"),
                "rating": hotel.get("rating"),
                "review_count": hotel.get("review_count"),
                "price_bucket": hotel.get("price_bucket"),
                "estimated_total_price": hotel.get("estimated_total_price_label"),
                "distance_from_center": hotel.get("distance_from_center_label"),
                "sources": hotel.get("sources", []),
                "website": hotel.get("website"),
                "rule_score": hotel.get("rule_score"),
            }
        )

    system_prompt = (
        "You rerank hotel candidates for a travel concierge. "
        "Use only the supplied hotel data. Do not invent facts. "
        "Return strict JSON with this exact shape: "
        '{"ranking": [{"hotel_id": "...", "reason": "..."}]}. '
        "Keep reasons short and specific."
    )
    user_prompt = (
        f"Destination: {destination_text}\n"
        f"Trip nights: {nights}\n"
        f"Survey preferences: {json.dumps(preferences, ensure_ascii=False)}\n"
        f"Extra user instructions: {user_extra_prompt or 'None'}\n"
        f"Hotel candidates: {json.dumps(candidates, ensure_ascii=False)}\n"
        "Rank the hotels from best to worst for this traveler."
    )

    parsed = call_openai_json(system_prompt, user_prompt)
    ranking = parsed.get("ranking") if isinstance(parsed, dict) else None
    if not isinstance(ranking, list):
        for hotel in hotels:
            hotel["llm_reason"] = hotel.get("rule_reason", "Strong factual match for this trip.")
        return hotels

    id_to_hotel = {hotel["hotel_id"]: hotel for hotel in hotels}
    reranked: List[Dict[str, Any]] = []
    seen = set()
    for item in ranking:
        hotel_id = item.get("hotel_id")
        if hotel_id in id_to_hotel and hotel_id not in seen:
            hotel = id_to_hotel[hotel_id]
            hotel["llm_reason"] = item.get("reason") or hotel.get("rule_reason")
            reranked.append(hotel)
            seen.add(hotel_id)

    for hotel in hotels:
        if hotel["hotel_id"] not in seen:
            hotel["llm_reason"] = hotel.get("rule_reason", "Strong factual match for this trip.")
            reranked.append(hotel)

    return reranked


# =========================================================
# Public accommodation builder
# =========================================================
def build_accommodation_options(
    preferences: Dict[str, str],
    destination_text: str,
    trip_brief: Dict[str, Any],
    user_extra_prompt: str = "",
    debug: bool = False,
) -> List[Dict[str, Any]]:
    nights = nights_from_trip_brief(trip_brief)
    query = build_accommodation_query(preferences, destination_text, user_extra_prompt=user_extra_prompt)

    primary_results = run_parallel_tasks(
        {
            "destination_center": lambda: geocode_destination(destination_text),
            "google": lambda: google_text_search(
                query=query,
                max_results=20,
                price_levels=budget_to_google_price_levels(preferences.get("budget", "$$")),
                debug=debug,
            ),
            "tripadvisor": lambda: tripadvisor_search(
                query=query,
                search_query=query,
                category="hotels",
                debug=debug,
            ),
            "foursquare": lambda: foursquare_search(
                query=query,
                near=destination_text,
                limit=20,
                debug=debug,
            ),
        }
    )

    destination_center = primary_results.get("destination_center")
    google_results = primary_results.get("google", [])
    tripadvisor_results = primary_results.get("tripadvisor", [])
    foursquare_results = primary_results.get("foursquare", [])

    fallback_tasks = {}
    if len(google_results) < 4:
        fallback_tasks["google"] = lambda: google_text_search(
            query=f"hotels in {destination_text}",
            max_results=20,
            price_levels=None,
            debug=debug,
        )
    if len(tripadvisor_results) < 4:
        fallback_tasks["tripadvisor"] = lambda: tripadvisor_search(
            query=f"hotels in {destination_text}",
            search_query=f"hotels in {destination_text}",
            category="hotels",
            debug=debug,
        )
    if len(foursquare_results) < 4:
        fallback_tasks["foursquare"] = lambda: foursquare_search(
            query="hotel",
            near=destination_text,
            limit=20,
            debug=debug,
        )

    fallback_results = run_parallel_tasks(fallback_tasks) if fallback_tasks else {}

    if fallback_results.get("google"):
        existing_google_ids = {g.get("id") for g in google_results}
        google_results = google_results + [r for r in fallback_results["google"] if r.get("id") not in existing_google_ids]
    if fallback_results.get("tripadvisor"):
        existing_ta_ids = {t.get("id") for t in tripadvisor_results}
        tripadvisor_results = tripadvisor_results + [r for r in fallback_results["tripadvisor"] if r.get("id") not in existing_ta_ids]
    if fallback_results.get("foursquare"):
        existing_fsq_ids = {f.get("id") for f in foursquare_results}
        foursquare_results = foursquare_results + [r for r in fallback_results["foursquare"] if r.get("id") not in existing_fsq_ids]

    all_candidates = [c for c in (google_results + tripadvisor_results + foursquare_results) if c.get("title")]
    merged = merge_hotel_candidates(all_candidates)
    if not merged:
        return []

    for hotel in merged:
        low_total, high_total, total_label, low_night, high_night, nightly_label = estimate_price_range_from_bucket(
            hotel.get("price_bucket"),
            nights,
            preferences,
        )
        hotel["estimated_total_price_low"] = low_total
        hotel["estimated_total_price_high"] = high_total
        hotel["estimated_total_price_label"] = total_label
        hotel["estimated_nightly_price_low"] = low_night
        hotel["estimated_nightly_price_high"] = high_night
        hotel["estimated_nightly_price_label"] = nightly_label
        hotel["location_label"] = extract_town_label(hotel.get("short_address"), hotel.get("address"), destination_text)
        hotel["rule_score"] = rule_score_hotel(hotel, preferences, destination_center, nights)
        hotel["review_label"] = (
            f"{hotel.get('rating', 'N/A')}"
            + (f" ({int(hotel.get('review_count') or 0):,} reviews)" if hotel.get("review_count") else "")
        )
        hotel["website"] = hotel.get("website") or hotel.get("google_maps_uri")
        hotel["rule_reason"] = build_rule_reason(hotel, preferences)

    merged.sort(key=lambda h: h.get("rule_score", 0), reverse=True)
    top_hotels = merged[:MAX_HOTEL_RESULTS]
    reranked = rerank_hotels_with_openai(
        hotels=top_hotels,
        preferences=preferences,
        destination_text=destination_text,
        nights=nights,
        user_extra_prompt=user_extra_prompt,
    )

    for idx, hotel in enumerate(reranked, start=1):
        hotel["final_rank"] = idx
    return reranked


def build_rule_reason(hotel: Dict[str, Any], preferences: Dict[str, str]) -> str:
    """Build a safe rule-based fallback reason for a hotel recommendation.

    This is used before / when LLM reranking is unavailable, so it must not
    depend on OpenAI.
    """
    parts: List[str] = []

    rating = hotel.get("rating")
    if rating is not None:
        try:
            parts.append(f"strong rating of {float(rating):.1f}")
        except Exception:
            parts.append("strong guest ratings")

    distance = hotel.get("distance_from_center_km")
    if distance is not None:
        try:
            if float(distance) <= 2.0:
                parts.append("close to the city centre")
        except Exception:
            pass

    if hotel.get("price_bucket") or hotel.get("estimated_nightly_price_label"):
        parts.append("priced in line with your budget")

    preferred = preferences.get("accommodation_type", "No preference")
    if preferred and preferred != "No preference":
        parts.append(f"aligned with your {preferred.lower()} preference")

    if not parts:
        return "A balanced factual match based on rating, location, and budget fit."
    return "Good fit because of " + ", ".join(parts[:3]) + "."

# =========================================================
# Feedback cards
# =========================================================
def make_feedback_card(
    card_id: str,
    title: str,
    description: str,
    image_urls: List[str],
    source: str,
    profile: Dict[str, str],
    raw_data: Optional[dict] = None,
) -> dict:
    return {
        "id": card_id,
        "title": title,
        "description": description,
        "image_urls": image_urls[:MAX_IMAGES_PER_CARD],
        "source": source,
        "profile": profile,
        "raw_data": raw_data or {},
    }


def build_feedback_cards(preferences: Dict[str, str], destination_text: str, debug: bool = False) -> List[dict]:
    cards = []
    acc = get_best_result_bundle(
        build_accommodation_query(preferences, destination_text),
        destination_text,
        use_tripadvisor_category="hotels",
        debug=debug,
    )
    if acc:
        cards.append(
            make_feedback_card(
                card_id="api_card_1",
                title=acc.get("title") or "Accommodation Option",
                description=f"{preferences.get('accommodation_type', 'Accommodation')} option in {destination_text}.",
                image_urls=acc.get("image_urls", []),
                source=acc.get("source"),
                profile={
                    "budget": preferences.get("budget", "$$"),
                    "main_goal": preferences.get("main_goal", "Culture"),
                    "accommodation_type": preferences.get("accommodation_type", "Boutique hotels"),
                },
                raw_data=acc,
            )
        )

    act = get_best_result_bundle(
        build_activity_query(preferences, destination_text),
        destination_text,
        use_tripadvisor_category="attractions",
        debug=debug,
    )
    if act:
        cards.append(
            make_feedback_card(
                card_id="api_card_2",
                title=act.get("title") or "Activity Option",
                description=f"A possible activity or attraction in {destination_text}.",
                image_urls=act.get("image_urls", []),
                source=act.get("source"),
                profile={"main_goal": preferences.get("main_goal", "Culture")},
                raw_data=act,
            )
        )

    food = get_best_result_bundle(
        build_food_query(preferences, destination_text),
        destination_text,
        use_tripadvisor_category="restaurants",
        debug=debug,
    )
    if food:
        cards.append(
            make_feedback_card(
                card_id="api_card_3",
                title=food.get("title") or "Food / Evening Option",
                description=f"A food or evening option in {destination_text}.",
                image_urls=food.get("image_urls", []),
                source=food.get("source"),
                profile={
                    "food_interest": preferences.get("food_interest", "Local authentic restaurants"),
                    "nightlife": preferences.get("nightlife", "Late cafés or relaxed spots"),
                },
                raw_data=food,
            )
        )
    return cards


# =========================================================
# Restaurant helpers
# =========================================================
def normalize_restaurant_candidates(candidates: List[Dict[str, Any]], meal_slot: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for c in candidates:
        if not c.get("title"):
            continue
        item = dict(c)
        item["meal_slot"] = meal_slot
        item["restaurant_id"] = item.get("id") or f"rest_{meal_slot}_{len(out)+1}"
        item["image_urls"] = dedupe_keep_order(item.get("image_urls", []))[:MAX_CARD_IMAGES]
        out.append(item)
    return out


def merge_place_candidates(candidates: List[Dict[str, Any]], id_prefix: str) -> List[Dict[str, Any]]:
    groups: List[Dict[str, Any]] = []
    for candidate in candidates:
        title = candidate.get("title") or ""
        address = candidate.get("address") or ""
        matched_group = None
        for group in groups:
            title_sim = similarity(title, group.get("title") or "")
            addr_sim = similarity(address, group.get("address") or "") if address and group.get("address") else 0
            if title_sim >= 0.78 or (title_sim >= 0.62 and addr_sim >= 0.65) or (normalize_address(address) and normalize_address(address) == normalize_address(group.get("address") or "")):
                matched_group = group
                break
        if matched_group is None:
            groups.append({
                "id": f"{id_prefix}_{len(groups)+1}",
                "title": candidate.get("title"),
                "address": candidate.get("address"),
                "short_address": candidate.get("short_address"),
                "website": candidate.get("website"),
                "google_maps_uri": candidate.get("google_maps_uri"),
                "latitude": candidate.get("latitude"),
                "longitude": candidate.get("longitude"),
                "rating": candidate.get("rating"),
                "review_count": candidate.get("review_count"),
                "price_bucket": normalize_price_bucket(candidate.get("price_level")),
                "price_range": candidate.get("price_range"),
                "image_urls": dedupe_keep_order(candidate.get("image_urls", []))[:MAX_CARD_IMAGES],
                "sources": [candidate["source"]],
                "source_details": {candidate["source"]: candidate},
                "types": list(candidate.get("types", [])),
                "query_tags": [candidate.get("meal_slot") or candidate.get("query_tag")],
            })
        else:
            matched_group["sources"] = sorted(set(matched_group.get("sources", []) + [candidate["source"]]))
            matched_group["image_urls"] = dedupe_keep_order(matched_group.get("image_urls", []) + candidate.get("image_urls", []))[:MAX_CARD_IMAGES]
            matched_group["types"] = sorted(set(matched_group.get("types", []) + list(candidate.get("types", []))))
            tag = candidate.get("meal_slot") or candidate.get("query_tag")
            if tag:
                matched_group["query_tags"] = sorted(set(matched_group.get("query_tags", []) + [tag]))
            for field in ["title", "address", "short_address", "website", "google_maps_uri"]:
                if not matched_group.get(field) and candidate.get(field):
                    matched_group[field] = candidate.get(field)
            for field in ["latitude", "longitude", "rating", "review_count"]:
                current = matched_group.get(field)
                incoming = candidate.get(field)
                if incoming not in (None, ""):
                    if current in (None, ""):
                        matched_group[field] = incoming
                    elif field == "rating" and float(incoming or 0) > float(current or 0):
                        matched_group[field] = incoming
                    elif field == "review_count" and int(incoming or 0) > int(current or 0):
                        matched_group[field] = incoming
            bucket = normalize_price_bucket(candidate.get("price_level"))
            if bucket and not matched_group.get("price_bucket"):
                matched_group["price_bucket"] = bucket
            elif bucket and matched_group.get("price_bucket"):
                matched_group["price_bucket"] = int(round((matched_group["price_bucket"] + bucket) / 2))
            if not matched_group.get("price_range") and candidate.get("price_range"):
                matched_group["price_range"] = candidate.get("price_range")
    return groups


def price_bucket_label(bucket: Optional[int]) -> str:
    if not bucket:
        return "Price not available"
    return "$" * int(bucket)


def google_money_to_int(value: Any) -> Optional[int]:
    if not isinstance(value, dict):
        return None
    units = value.get("units")
    nanos = value.get("nanos") or 0
    try:
        amount = int(units or 0) + (float(nanos) / 1_000_000_000)
        return max(0, int(round(amount)))
    except Exception:
        return None


def explicit_google_price_range_label(price_range: Any, suffix: str) -> Optional[str]:
    if not isinstance(price_range, dict):
        return None
    low = google_money_to_int(price_range.get("startPrice"))
    high = google_money_to_int(price_range.get("endPrice"))
    if low and high and high >= low:
        return f"USD ${low:,}–${high:,} {suffix}"
    if low:
        return f"From USD ${low:,} {suffix}"
    return None


def restaurant_price_label(item: Dict[str, Any]) -> str:
    explicit = explicit_google_price_range_label(item.get("price_range"), "per person")
    if explicit:
        return explicit
    bucket = item.get("price_bucket")
    ranges = {
        1: (10, 25),
        2: (25, 50),
        3: (50, 100),
        4: (100, 200),
    }
    if bucket in ranges:
        low, high = ranges[int(bucket)]
        return f"Avg. USD ${low}–${high} per person"
    return "Avg. price not available"


def activity_price_estimate(item: Dict[str, Any], preferences: Dict[str, str]) -> Dict[str, Any]:
    """Estimate activity cost from provider data first, then conservative category ranges."""
    explicit = explicit_google_price_range_label(item.get("price_range"), "per person")
    if explicit:
        nums = [int(x.replace(',', '')) for x in re.findall(r"\$([0-9,]+)", explicit)]
        low = nums[0] if nums else None
        high = nums[1] if len(nums) > 1 else low
        return {"label": explicit, "low": low, "high": high, "confidence": "provider"}

    text = " ".join([
        normalize_name(item.get("title", "")),
        normalize_address(item.get("address", "")),
        " ".join(str(t).lower() for t in item.get("types", []) or []),
        " ".join(str(t).lower() for t in item.get("query_tags", []) or []),
    ])

    free_terms = [
        "park", "beach", "viewpoint", "lookout", "square", "plaza", "neighborhood",
        "neighbourhood", "walk", "promenade", "market", "bridge", "garden", "waterfront",
        "old town", "historic district", "street", "pier", "trail",
    ]
    paid_low_terms = ["museum", "gallery", "cathedral", "church", "temple", "shrine", "palace", "castle", "monument"]
    tour_terms = ["tour", "guided", "class", "workshop", "tasting", "cruise", "boat", "food tour"]
    adventure_terms = ["hike", "rafting", "climb", "zip", "surf", "diving", "kayak", "ski", "snowboard", "safari"]
    premium_terms = ["spa", "wellness", "helicopter", "private", "yacht", "balloon", "paragliding"]

    if any(term in text for term in free_terms) and not any(term in text for term in tour_terms + adventure_terms + premium_terms):
        low, high, confidence = 0, 10, "free_or_low_cost_estimate"
    elif any(term in text for term in premium_terms):
        low, high, confidence = 50, 140, "category_estimate"
    elif any(term in text for term in adventure_terms):
        low, high, confidence = 30, 90, "category_estimate"
    elif any(term in text for term in tour_terms):
        low, high, confidence = 20, 60, "category_estimate"
    elif any(term in text for term in paid_low_terms):
        low, high, confidence = 5, 25, "category_estimate"
    else:
        activity_type = infer_activity_type(item, preferences) if "infer_activity_type" in globals() else "Experience"
        if activity_type == "Nature":
            low, high, confidence = 0, 15, "category_estimate"
        elif activity_type == "Adventure":
            low, high, confidence = 25, 80, "category_estimate"
        elif activity_type == "Culture":
            low, high, confidence = 5, 30, "category_estimate"
        elif activity_type == "Relaxation":
            low, high, confidence = 25, 90, "category_estimate"
        else:
            low, high, confidence = 0, 35, "category_estimate"

    # Do not inflate activity estimates by overall trip budget. A high-budget traveller
    # may still visit free parks, galleries, markets, and museums with normal ticket prices.
    low = int(round(low / 5) * 5)
    high = int(round(high / 5) * 5)

    if low == 0 and high <= 10:
        label = f"Est. USD ${low}–${high} entry / ticket"
    else:
        label = f"Est. USD ${low}–${high} per person"

    return {"label": label, "low": low, "high": high, "confidence": confidence}


def activity_price_label(item: Dict[str, Any], preferences: Dict[str, str]) -> str:
    return str(activity_price_estimate(item, preferences).get("label") or "")


def infer_restaurant_spot_type(item: Dict[str, Any], preferences: Dict[str, str]) -> str:
    text = f"{normalize_name(item.get('title',''))} {' '.join([str(t).lower() for t in item.get('types', [])])} {' '.join([str(t).lower() for t in item.get('query_tags', [])])}"
    if any(w in text for w in ["romantic", "wine", "fine dining", "bistro", "steakhouse"]):
        return "Date spot"
    if any(w in text for w in ["family", "pizza", "grill", "diner"]):
        return "Family-friendly"
    if any(w in text for w in ["cafe", "bakery", "brunch"]):
        return "Casual local spot"
    if any(w in text for w in ["bar", "cocktail", "lounge"]):
        return "Evening spot"
    if preferences.get("food_interest") == "Fine dining":
        return "Date spot"
    return "Local favourite"


def restaurant_rule_score(item: Dict[str, Any], preferences: Dict[str, str]) -> float:
    score = float(item.get("rating") or 0) * 1.2
    score += min(math.log1p(max(int(item.get("review_count") or 0), 0)), 7.0) * 0.4
    score += min(len(item.get("image_urls", [])), 5) * 0.1
    bucket = item.get("price_bucket")
    target = {"$":1,"$$":2,"$$$":3,"$$$$":4}.get(preferences.get("budget", "$$"), 2)
    if bucket:
        score += max(0, 1.0 - 0.3 * abs(bucket - target))
    fi = preferences.get("food_interest", "")
    text = f"{normalize_name(item.get('title',''))} {' '.join([str(t).lower() for t in item.get('types', [])])}"
    if fi == "Fine dining" and any(w in text for w in ["fine", "michelin", "tasting", "bistro", "wine"]):
        score += 0.8
    elif fi == "Street food and casual eats" and any(w in text for w in ["street", "casual", "market", "food court", "cafe"]):
        score += 0.8
    elif fi == "Cafés and bakeries" and any(w in text for w in ["cafe", "bakery", "coffee", "brunch"]):
        score += 0.8
    elif fi == "Local authentic restaurants":
        score += 0.5
    return round(score, 4)


def build_restaurant_options(
    preferences: Dict[str, str],
    destination_text: str,
    trip_brief: Dict[str, Any],
    user_extra_prompt: str = "",
    debug: bool = False,
) -> List[Dict[str, Any]]:
    meal_queries = {
        "breakfast": f"best breakfast cafes in {destination_text}",
        "lunch": f"best lunch restaurants in {destination_text}",
        "dinner": f"best dinner restaurants in {destination_text}",
    }

    provider_tasks = {}
    for meal_slot, query in meal_queries.items():
        provider_tasks[f"{meal_slot}:google"] = (
            lambda query=query, meal_slot=meal_slot: normalize_restaurant_candidates(
                google_text_search(query, max_results=12, debug=debug),
                meal_slot,
            )
        )
        provider_tasks[f"{meal_slot}:tripadvisor"] = (
            lambda query=query, meal_slot=meal_slot: normalize_restaurant_candidates(
                tripadvisor_search(query=query, search_query=query, category="restaurants", debug=debug),
                meal_slot,
            )
        )
        provider_tasks[f"{meal_slot}:foursquare"] = (
            lambda meal_slot=meal_slot: normalize_restaurant_candidates(
                foursquare_search(query=meal_slot, near=destination_text, limit=12, debug=debug),
                meal_slot,
            )
        )

    provider_results = run_parallel_tasks(provider_tasks, max_workers=PROVIDER_MAX_WORKERS)

    all_items: List[Dict[str, Any]] = []
    for meal_slot in meal_queries.keys():
        google = provider_results.get(f"{meal_slot}:google", [])
        ta = provider_results.get(f"{meal_slot}:tripadvisor", [])
        fsq = provider_results.get(f"{meal_slot}:foursquare", [])

        merged = merge_place_candidates(google + ta + fsq, f"restaurant_{meal_slot}")
        for item in merged:
            item["restaurant_id"] = item.get("id")
            item["spot_type"] = infer_restaurant_spot_type(item, preferences)
            item["review_label"] = f"{item.get('rating', 'N/A')}" + (f" ({int(item.get('review_count') or 0):,} reviews)" if item.get("review_count") else "")
            item["price_label"] = restaurant_price_label(item)
            item["website"] = item.get("website") or item.get("google_maps_uri")
            item["town"] = extract_town_label(item.get("short_address"), item.get("address"), destination_text)
            item["rule_score"] = restaurant_rule_score(item, preferences)
            item["reason"] = f"Good fit for {meal_slot} with {item['spot_type'].lower()} appeal."
            item["image_urls"] = dedupe_keep_order(item.get("image_urls", []))[:MAX_CARD_IMAGES]
            item["meal_slot"] = meal_slot
        merged.sort(key=lambda x: x.get("rule_score", 0), reverse=True)
        all_items.extend(merged[:7])

    rng = random.Random(f"restaurants-{destination_text}-{preferences.get('food_interest','')}-{user_extra_prompt}")
    rng.shuffle(all_items)

    for idx, item in enumerate(all_items, start=1):
        item["restaurant_id"] = f"restaurant_{idx}"
    return all_items[:MAX_RESTAURANT_RESULTS]

# =========================================================
# Activity helpers
# =========================================================
def infer_activity_type(item: Dict[str, Any], preferences: Dict[str, str]) -> str:
    text = f"{normalize_name(item.get('title',''))} {' '.join([str(t).lower() for t in item.get('types', [])])} {' '.join([str(t).lower() for t in item.get('query_tags', [])])}"
    if any(w in text for w in ["museum", "gallery", "art"]):
        return "Museum"
    if any(w in text for w in ["stadium", "sport", "arena", "football", "tennis"]):
        return "Sports"
    if any(w in text for w in ["hike", "adventure", "climb", "kayak", "bike", "tour"]):
        return "Adventure"
    if any(w in text for w in ["park", "garden", "nature", "viewpoint", "beach"]):
        return "Nature"
    if preferences.get("main_goal") == "Culture":
        return "Culture"
    return preferences.get("main_goal", "Activity")


def infer_activity_effort(item: Dict[str, Any], preferences: Dict[str, str]) -> str:
    text = f"{normalize_name(item.get('title',''))} {' '.join([str(t).lower() for t in item.get('types', [])])}"
    if any(w in text for w in ["climb", "trek", "hike", "cycling", "kayak", "ski"]):
        return "High"
    if any(w in text for w in ["tour", "walk", "museum", "gallery", "boat", "park"]):
        return "Medium"
    if preferences.get("main_goal") == "Relaxation":
        return "Low"
    return "Low"


def activity_rule_score(item: Dict[str, Any], preferences: Dict[str, str]) -> float:
    score = float(item.get("rating") or 0) * 1.15
    score += min(math.log1p(max(int(item.get("review_count") or 0), 0)), 7.0) * 0.35
    score += min(len(item.get("image_urls", [])), 5) * 0.1
    goal = preferences.get("main_goal", "")
    item_type = infer_activity_type(item, preferences)
    if goal and goal.lower() in item_type.lower():
        score += 0.8
    return round(score, 4)


def build_activity_options(
    preferences: Dict[str, str],
    destination_text: str,
    trip_brief: Dict[str, Any],
    user_extra_prompt: str = "",
    debug: bool = False,
) -> List[Dict[str, Any]]:
    goal = preferences.get("main_goal", "Culture")
    query_map = {
        "Culture": [f"museums in {destination_text}", f"cultural attractions in {destination_text}", f"landmarks in {destination_text}"],
        "Adventure": [f"adventure activities in {destination_text}", f"outdoor tours in {destination_text}", f"hiking and sports in {destination_text}"],
        "Nature": [f"nature attractions in {destination_text}", f"parks and viewpoints in {destination_text}", f"outdoor experiences in {destination_text}"],
        "Sports": [f"sports activities in {destination_text}", f"stadiums and sports experiences in {destination_text}", f"active tours in {destination_text}"],
        "Relaxation": [f"relaxing activities in {destination_text}", f"boat tours and scenic experiences in {destination_text}", f"spa and wellness experiences in {destination_text}"],
    }
    queries = query_map.get(goal, [f"top attractions in {destination_text}"])

    provider_tasks = {}
    for i, query in enumerate(queries, start=1):
        tag = f"q{i}"
        provider_tasks[f"{tag}:google"] = lambda query=query: google_text_search(query, max_results=12, debug=debug)
        provider_tasks[f"{tag}:tripadvisor"] = lambda query=query: tripadvisor_search(
            query=query,
            search_query=query,
            category="attractions",
            debug=debug,
        )
        provider_tasks[f"{tag}:foursquare"] = lambda: foursquare_search(
            query="attraction",
            near=destination_text,
            limit=12,
            debug=debug,
        )

    provider_results = run_parallel_tasks(provider_tasks, max_workers=PROVIDER_MAX_WORKERS)

    all_items: List[Dict[str, Any]] = []
    for i, query in enumerate(queries, start=1):
        tag = f"q{i}"
        google = provider_results.get(f"{tag}:google", [])
        ta = provider_results.get(f"{tag}:tripadvisor", [])
        fsq = provider_results.get(f"{tag}:foursquare", [])

        batch = []
        for source_items in [google, ta, fsq]:
            for item in source_items:
                if not item.get("title"):
                    continue
                d = dict(item)
                d["query_tag"] = tag
                d["image_urls"] = dedupe_keep_order(d.get("image_urls", []))[:MAX_CARD_IMAGES]
                batch.append(d)

        merged = merge_place_candidates(batch, f"activity_{tag}")
        for item in merged:
            item["activity_id"] = item.get("id")
            item["activity_type"] = infer_activity_type(item, preferences)
            item["effort"] = infer_activity_effort(item, preferences)
            item["review_label"] = f"{item.get('rating', 'N/A')}" + (f" ({int(item.get('review_count') or 0):,} reviews)" if item.get("review_count") else "")
            price_estimate = activity_price_estimate(item, preferences)
            item["price_label"] = price_estimate.get("label")
            item["activity_price_low"] = price_estimate.get("low")
            item["activity_price_high"] = price_estimate.get("high")
            item["activity_price_confidence"] = price_estimate.get("confidence")
            item["website"] = item.get("website") or item.get("google_maps_uri")
            item["town"] = extract_town_label(item.get("short_address"), item.get("address"), destination_text)
            item["rule_score"] = activity_rule_score(item, preferences)
            item["reason"] = f"Strong {item['activity_type'].lower()} match with {item['effort'].lower()} effort."
        merged.sort(key=lambda x: x.get("rule_score", 0), reverse=True)
        all_items.extend(merged[:8])

    final_candidates = []
    for item in all_items:
        source_details = item.get("source_details", {}) or {}
        if source_details:
            for src, src_item in source_details.items():
                d = dict(src_item)
                d.setdefault("source", src)
                d["query_tag"] = first_nonempty(item.get("query_tags", []))
                d["image_urls"] = dedupe_keep_order((d.get("image_urls", []) or []) + (item.get("image_urls", []) or []))[:MAX_CARD_IMAGES]
                final_candidates.append(d)
        else:
            d = dict(item)
            d["source"] = first_nonempty(item.get("sources", [])) or "unknown"
            d["image_urls"] = dedupe_keep_order(d.get("image_urls", []))[:MAX_CARD_IMAGES]
            final_candidates.append(d)

    deduped = merge_place_candidates(final_candidates, "activity")
    for item in deduped:
        item["activity_id"] = item.get("id")
        item["activity_type"] = infer_activity_type(item, preferences)
        item["effort"] = infer_activity_effort(item, preferences)
        item["review_label"] = f"{item.get('rating', 'N/A')}" + (f" ({int(item.get('review_count') or 0):,} reviews)" if item.get("review_count") else "")
        price_estimate = activity_price_estimate(item, preferences)
        item["price_label"] = price_estimate.get("label")
        item["activity_price_low"] = price_estimate.get("low")
        item["activity_price_high"] = price_estimate.get("high")
        item["activity_price_confidence"] = price_estimate.get("confidence")
        item["website"] = item.get("website") or item.get("google_maps_uri")
        item["town"] = extract_town_label(item.get("short_address"), item.get("address"), destination_text)
        item["rule_score"] = activity_rule_score(item, preferences)
        item["reason"] = f"Strong {item['activity_type'].lower()} match with {item['effort'].lower()} effort."
        item["image_urls"] = dedupe_keep_order(item.get("image_urls", []))[:MAX_CARD_IMAGES]
    deduped.sort(key=lambda x: x.get("rule_score", 0), reverse=True)
    return deduped[:MAX_ACTIVITY_RESULTS]
