# =========================================================
# itinerary_route.py
# Day-by-day itinerary generator with:
# - Real geo distances (haversine) for all transport legs
# - Smart hotel assignment per day block (consecutive, geo-optimal)
# - Gap filling with real suggested places based on preferences
# - TBD slots only when planning_style != "Fully planned"
# - No "directions unavailable" — silently skipped if no coords
# =========================================================

import json
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

for name in ["api_keys.env", ".env"]:
    candidate = Path(__file__).with_name(name)
    if candidate.exists():
        load_dotenv(dotenv_path=candidate, override=True)
        break

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL   = "gpt-4.1-mini"


# =========================================================
# Geo helpers
# =========================================================

def haversine_km(lat1, lon1, lat2, lon2) -> float:
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1))
         * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R * 2 * math.asin(math.sqrt(a))


def road_km(straight_km: float) -> float:
    return straight_km * 1.35


def centroid(items: List[Dict]) -> Optional[Tuple[float, float]]:
    """Average lat/lng of a list of items that have coordinates."""
    valid = [(i["latitude"], i["longitude"]) for i in items
             if i.get("latitude") is not None and i.get("longitude") is not None]
    if not valid:
        return None
    return (sum(v[0] for v in valid) / len(valid),
            sum(v[1] for v in valid) / len(valid))


def travel_label(from_item: Dict, to_item: Dict, budget: str = "$$") -> str:
    """
    Compute a human-readable transport label from coordinates.
    Returns empty string silently if coords are missing (no error message).
    """
    lat1 = from_item.get("latitude")
    lon1 = from_item.get("longitude")
    lat2 = to_item.get("latitude")
    lon2 = to_item.get("longitude")

    if None in (lat1, lon1, lat2, lon2):
        return ""   # silently omit — no "directions unavailable" message

    straight = haversine_km(lat1, lon1, lat2, lon2)
    road     = road_km(straight)
    luxury   = budget in ("$$$", "$$$$")

    if road <= 1.2:
        mode = "walking"
    elif road <= 3.0:
        mode = "taxi" if luxury else "walking"
    elif road <= 25.0:
        mode = "taxi" if luxury else "transit"
    else:
        mode = "taxi" if luxury else "driving"

    speed = {"walking": 5, "transit": 20, "taxi": 45, "driving": 45}[mode]
    wait  = 5 if mode == "transit" else 0
    mins  = max(2, round(((road / speed) * 60 + wait) / 5) * 5)

    if mins < 60:
        dur = f"{int(mins)} min"
    else:
        h, m = int(mins // 60), int(mins % 60)
        dur = f"{h} hr {m} min" if m else f"{h} hr"

    dist = f"{road * 1000:.0f} m" if road < 1.0 else f"{road:.1f} km"

    cfg = {
        "walking": ("🚶", "Walk"),
        "transit": ("🚇", "Transit"),
        "taxi":    ("🚕", "Taxi / Rideshare"),
        "driving": ("🚗", "Drive"),
    }[mode]

    return f"{cfg[0]} {cfg[1]} · {dur} ({dist})"


# =========================================================
# Hotel assignment — consecutive day blocks
# =========================================================

def assign_hotels_to_days(
    hotels: List[Dict],
    day_centroids: List[Optional[Tuple[float, float]]],
    trip_days: int,
) -> List[Optional[Dict]]:
    """
    Assign one hotel per day such that:
    1. Days in the same hotel form a CONSECUTIVE block (no ping-pong).
    2. The hotel chosen for each block is the closest one to that block's centroid.

    Returns a list of length trip_days, each element is a hotel dict or None.
    """
    if not hotels:
        return [None] * trip_days

    if len(hotels) == 1:
        return [hotels[0]] * trip_days

    # For each day, find the nearest hotel
    def nearest_hotel(c):
        if c is None:
            return hotels[0]
        best, best_d = hotels[0], float("inf")
        for h in hotels:
            if h.get("latitude") is None or h.get("longitude") is None:
                continue
            d = haversine_km(c[0], c[1], h["latitude"], h["longitude"])
            if d < best_d:
                best, best_d = h, d
        return best

    raw = [nearest_hotel(c) for c in day_centroids]

    # --- Enforce consecutive blocks via dynamic programming ---
    # We want the assignment to minimise total distance while keeping runs consecutive.
    # Simple greedy: once a hotel changes, it can't revert unless a clear majority of
    # remaining days favour the other hotel.
    result = [raw[0]]
    for i in range(1, trip_days):
        prev_hotel = result[-1]
        curr_hotel = raw[i]
        if curr_hotel == prev_hotel:
            result.append(curr_hotel)
            continue

        # Count how many of the remaining days (including this one) prefer curr_hotel
        remaining = raw[i:]
        prefer_curr = sum(1 for h in remaining if h == curr_hotel)
        prefer_prev = sum(1 for h in remaining if h == prev_hotel)

        # Only switch if the new hotel dominates the remaining days
        if prefer_curr > prefer_prev:
            result.append(curr_hotel)
        else:
            result.append(prev_hotel)

    return result


# =========================================================
# Build places payload
# =========================================================

def build_places_payload(accommodation, restaurants, activities) -> List[Dict]:
    places = []
    for item in accommodation:
        places.append({
            "id":        item.get("hotel_id", "hotel"),
            "type":      "accommodation",
            "name":      item.get("name", "Hotel"),
            "address":   item.get("address", ""),
            "latitude":  item.get("latitude"),
            "longitude": item.get("longitude"),
        })
    for item in restaurants:
        places.append({
            "id":        item.get("restaurant_id", "restaurant"),
            "type":      "restaurant",
            "name":      item.get("name", "Restaurant"),
            "address":   item.get("address", ""),
            "latitude":  item.get("latitude"),
            "longitude": item.get("longitude"),
            "meal_type": item.get("spot_type", ""),
            "price":     item.get("price", ""),
        })
    for item in activities:
        places.append({
            "id":           item.get("activity_id", "activity"),
            "type":         "activity",
            "name":         item.get("name", "Activity"),
            "address":      item.get("address", ""),
            "latitude":     item.get("latitude"),
            "longitude":    item.get("longitude"),
            "activity_type": item.get("activity_type", ""),
            "effort":       item.get("effort", ""),
        })
    return places


# =========================================================
# Route JSON / date helpers
# =========================================================

def uses_flexible_dates(preferences: Dict[str, Any]) -> bool:
    """True when the user chose flexible dates in the Streamlit survey."""
    dates_confirmed = str(preferences.get("dates_confirmed", "")).strip().lower()
    dates_mode = str(preferences.get("dates_mode", "")).strip().lower()
    date_mode = str(preferences.get("date_mode", "")).strip().lower()
    return (
        dates_confirmed == "flexible"
        or dates_mode in {"no, flexible", "flexible", "dates are flexible"}
        or date_mode in {"dates are flexible", "flexible"}
    )


def strip_markdown_fences(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_route_json(raw: str) -> Dict[str, Any]:
    """Parse model output robustly while still requiring valid JSON."""
    cleaned = strip_markdown_fences(raw)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def remove_flexible_calendar_dates(route: Dict[str, Any]) -> Dict[str, Any]:
    """Flexible-date itineraries should show Day 1, Day 2, etc., not calendar dates."""
    for day in route.get("days", []) or []:
        day["date"] = ""
        label = str(day.get("label") or "").strip()
        # Remove common ISO-style dates if the model accidentally put them into the label.
        label = re.sub(r"\s*[—-]\s*\d{4}-\d{2}-\d{2}\s*", " ", label).strip()
        day["label"] = label or f"Day {day.get('day_number', '')}".strip()
    return route

# =========================================================
# OpenAI prompt
# =========================================================

def build_route_prompt(
    destination, trip_days, start_date, end_date,
    places, preferences, hotel_day_map,
) -> str:
    budget         = preferences.get("budget", "$$")
    main_goal      = preferences.get("main_goal", "")
    trip_style     = preferences.get("trip_style", "")
    food           = preferences.get("food_interest", "")
    planning_style = preferences.get("planning_style", "Balanced")
    flexible_dates = uses_flexible_dates(preferences)
    date_line = (
        f"- Dates: Flexible dates ({trip_days} days)"
        if flexible_dates
        else f"- Dates: {start_date} to {end_date} ({trip_days} days)"
    )
    date_json_hint = '""' if flexible_dates else '"YYYY-MM-DD"'
    date_rule = (
        '10. The user selected flexible dates. Do NOT include calendar dates anywhere. '
        'Set every day.date to an empty string ("") and use labels like "Day 1 - ...".'
        if flexible_dates
        else '10. Include the matching calendar date for each day in YYYY-MM-DD format.'
    )

    restaurant_places = [p for p in places if p["type"] == "restaurant"]
    activity_places   = [p for p in places if p["type"] == "activity"]

    # Build hotel assignment note
    hotel_note_lines = []
    for day_num, hotel in enumerate(hotel_day_map, start=1):
        if hotel:
            hotel_note_lines.append(f"  Day {day_num}: Stay at {hotel['name']}")
    hotel_note = "\n".join(hotel_note_lines) if hotel_note_lines else "  (no hotels saved)"

    restaurant_ids = [p["id"] for p in restaurant_places]
    activity_ids   = [p["id"] for p in activity_places]

    if planning_style == "Fully planned":
        tbd_note  = "Do NOT add any TBD slots. Fill EVERY empty meal and activity slot with a real, specific suggested place."
        fill_note = f"Fill ALL gaps with specific real places in {destination} matching the traveller's preferences."
    elif planning_style in ("Mostly planned with some flexibility", "Balanced"):
        tbd_note  = "You may add at most 1-2 'TBD - explore locally' slots across the ENTIRE trip total, not per day."
        fill_note = f"Fill most gaps with specific real suggestions in {destination}. Minimise TBD slots."
    else:
        tbd_note  = "You may leave several meal and activity slots as 'TBD - explore locally'."
        fill_note = f"Add a few anchor suggestions; leave room for spontaneous exploration in {destination}."

    return f"""You are an expert travel planner building a detailed day-by-day itinerary.

TRIP:
- Destination: {destination}
{date_line}
- Budget: {budget} | Goal: {main_goal} | Style: {trip_style} | Food: {food}
- Planning style: {planning_style}

PRE-CHOSEN ACTIVITIES (include each EXACTLY ONCE, never repeat):
{json.dumps(activity_places, indent=2)}

PRE-CHOSEN RESTAURANTS (include each EXACTLY ONCE, never repeat):
{json.dumps(restaurant_places, indent=2)}

STRICT NO-REPEAT RULES (violations are not allowed):
- Every restaurant ID in {restaurant_ids} must appear in EXACTLY ONE slot total across all days.
- Every activity ID in {activity_ids} must appear in EXACTLY ONE slot total across all days.
- A place that has already been scheduled MUST NOT appear again anywhere in the itinerary.
- For gap meal slots NOT covered by pre-chosen restaurants: suggest a DIFFERENT real restaurant each time (suggested: true). Never reuse any restaurant name, pre-chosen or suggested.

HOTEL ASSIGNMENT (do not change):
{hotel_note}

FILLING GAPS:
{fill_note}
{tbd_note}

When adding suggested places mark them with "suggested": true.
Give real names, real addresses in {destination}, and realistic coordinates.
Only use real well-known places. Every suggested restaurant must be a unique name not used anywhere else.

RULES:
1. Create exactly {trip_days} days.
2. Each day: morning -> afternoon -> evening.
3. GROUP geographically nearby places on the same day — use lat/lng to minimise travel.
4. Spread activities evenly — do NOT front-load Day 1.
5. Each restaurant goes into one meal slot (breakfast / lunch / dinner).
6. Do NOT add the hotel as a daily activity slot. Show it only in the "hotel" field per day.
7. For "transport_to_next": write "next_id:PLACE_ID". For suggested places use their name like "next_id:suggested_Quincy_Market".
8. Give realistic time windows per slot (e.g. "9:00 AM - 11:00 AM").
9. Add 3-4 practical local tips at the end.
{date_rule}

Respond ONLY with valid JSON, no markdown fences, no extra text:
{{
  "destination": "{destination}",
  "summary": "One sentence trip summary",
  "days": [
    {{
      "day_number": 1,
      "date": {date_json_hint},
      "label": "Day 1 - Arrival & First Impressions",
      "hotel": {{"name": "Hotel name", "id": "hotel_id"}},
      "slots": [
        {{
          "place_id": "activity_1",
          "suggested": false,
          "time": "9:00 AM - 11:00 AM",
          "type": "activity",
          "name": "Place name",
          "address": "Full address",
          "latitude": 42.123,
          "longitude": -71.456,
          "description": "What to do / expect here",
          "transport_to_next": "next_id:rest_2"
        }}
      ]
    }}
  ],
  "tips": ["tip 1", "tip 2", "tip 3"]
}}
"""


# =========================================================
# Deduplication — safety net in case OpenAI repeats places
# =========================================================

def deduplicate_route(route, places):
    """
    Remove any slot where the same place_id (or same name for suggested places)
    appears more than once across the entire itinerary.
    Keeps the first occurrence, removes all subsequent ones.
    """
    seen_ids   = set()
    seen_names = set()  # for suggested places that have no stable id

    for day in route.get("days", []):
        kept_slots = []
        for slot in day.get("slots", []):
            place_id  = slot.get("place_id", "")
            name      = slot.get("name", "").strip().lower()
            suggested = slot.get("suggested", False)
            is_tbd    = "tbd" in name or "explore locally" in name

            # TBD slots are always kept (they are placeholders, not real places)
            if is_tbd:
                kept_slots.append(slot)
                continue

            # Pre-chosen places: deduplicate by place_id
            if not suggested and place_id:
                if place_id in seen_ids:
                    continue  # duplicate — skip
                seen_ids.add(place_id)
                kept_slots.append(slot)
            # Suggested places: deduplicate by name
            else:
                if name and name in seen_names:
                    continue  # duplicate suggested place — skip
                if name:
                    seen_names.add(name)
                kept_slots.append(slot)

        day["slots"] = kept_slots

    return route

# =========================================================
# Patch transport legs with real geo travel labels
# =========================================================

def patch_transport_legs(route, places, budget):
    # Build lookup from both pre-chosen ids and suggested names
    id_to_place = {p["id"]: p for p in places}

    for day in route.get("days", []):
        slots = day.get("slots", [])
        for i, slot in enumerate(slots):
            # Last slot — no transport needed
            if i == len(slots) - 1:
                slot["transport_to_next"] = ""
                continue

            raw = slot.get("transport_to_next", "")

            # Current place coords — prefer slot's own lat/lng (covers suggested places)
            current_place = {
                "latitude":  slot.get("latitude") or id_to_place.get(slot.get("place_id", ""), {}).get("latitude"),
                "longitude": slot.get("longitude") or id_to_place.get(slot.get("place_id", ""), {}).get("longitude"),
            }

            # Next place
            next_slot = slots[i + 1]
            if raw.startswith("next_id:"):
                next_id = raw.replace("next_id:", "").strip()
                # Try id lookup first, then fall back to next slot coords
                looked_up = id_to_place.get(next_id)
                if looked_up:
                    next_place = looked_up
                else:
                    next_place = {
                        "latitude":  next_slot.get("latitude"),
                        "longitude": next_slot.get("longitude"),
                    }
            else:
                next_place = {
                    "latitude":  next_slot.get("latitude") or id_to_place.get(next_slot.get("place_id", ""), {}).get("latitude"),
                    "longitude": next_slot.get("longitude") or id_to_place.get(next_slot.get("place_id", ""), {}).get("longitude"),
                }

            label = travel_label(current_place, next_place, budget)
            slot["transport_to_next"] = label  # empty string if no coords — rendered silently

    return route


# =========================================================
# Main entry point
# =========================================================

def generate_day_by_day_route(
    destination, trip_days, start_date, end_date,
    accommodation, restaurants, activities, preferences,
) -> Optional[Dict]:

    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY is not set. Check your api_keys.env file.")

    places = build_places_payload(accommodation, restaurants, activities)
    budget = preferences.get("budget", "$$")

    # --- Pre-compute hotel assignment ---
    # We first need to know roughly which activities fall on which day.
    # Since we haven't scheduled yet, we approximate by splitting activities evenly.
    activity_places = [p for p in places if p["type"] == "activity"]
    restaurant_places = [p for p in places if p["type"] == "restaurant"]
    hotel_places = [p for p in places if p["type"] == "accommodation"]

    # Split non-hotel places into trip_days buckets to estimate day centroids
    non_hotel = activity_places + restaurant_places
    day_centroids = []
    chunk = max(1, len(non_hotel) // trip_days) if non_hotel else 1
    for d in range(trip_days):
        start_idx = d * chunk
        end_idx   = start_idx + chunk if d < trip_days - 1 else len(non_hotel)
        bucket    = non_hotel[start_idx:end_idx]
        day_centroids.append(centroid(bucket) if bucket else None)

    hotel_day_map = assign_hotels_to_days(hotel_places, day_centroids, trip_days)

    # --- Ask OpenAI to schedule everything ---
    prompt = build_route_prompt(
        destination=destination,
        trip_days=trip_days,
        start_date=start_date,
        end_date=end_date,
        places=places,
        preferences=preferences,
        hotel_day_map=hotel_day_map,
    )

    route = None
    last_error = None

    for attempt in range(2):
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": OPENAI_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a travel itinerary planner. Return strict valid JSON only. Do not use markdown.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0,
                "max_tokens": 8000,
                "response_format": {"type": "json_object"},
            },
            timeout=90,
        )
        response.raise_for_status()
        raw = response.json()["choices"][0]["message"]["content"].strip()

        try:
            route = parse_route_json(raw)
            break
        except json.JSONDecodeError as e:
            last_error = e
            prompt += (
                "\n\nYour previous response was invalid JSON. "
                "Regenerate the itinerary as one strict JSON object only. "
                "All property names and string values must use double quotes."
            )

    if route is None:
        raise ValueError(f"OpenAI returned invalid itinerary JSON: {last_error}")

    if uses_flexible_dates(preferences):
        route = remove_flexible_calendar_dates(route)

    # --- Remove any duplicate places OpenAI may have scheduled ---
    route = deduplicate_route(route, places)

    # --- Patch all transport legs with real geo data ---
    route = patch_transport_legs(route, places, budget)

    return route
