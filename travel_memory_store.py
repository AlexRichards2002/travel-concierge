from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    import gspread
except Exception:
    gspread = None

try:
    import streamlit as st
except Exception:
    st = None

SHEET_NAME = "memory_profiles"
HEADERS = [
    "profile_id",
    "first_name",
    "last_name",
    "name_key",
    "profile_summary",
    "core_answers_json",
    "adaptive_answers_json",
    "feedback_events_json",
    "created_at",
    "updated_at",
    "is_deleted",
]


class GoogleSheetsMemoryError(Exception):
    pass


def normalize_name_part(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value


def normalize_name_key(first_name: str, last_name: str) -> str:
    first = normalize_name_part(first_name)
    last = normalize_name_part(last_name)
    return f"{first}_{last}".strip("_")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json_dumps(value: Any) -> str:
    return json.dumps(value or {}, ensure_ascii=False, sort_keys=True)


def _json_loads(value: Any, fallback: Any) -> Any:
    if value in (None, ""):
        return fallback
    try:
        return json.loads(value)
    except Exception:
        return fallback


def _get_secret(name: str, default: Optional[Any] = None) -> Any:
    if st is not None:
        try:
            if name in st.secrets:
                return st.secrets[name]
        except Exception:
            pass
    return os.getenv(name, default)


def _service_account_info() -> Dict[str, Any]:
    if st is not None:
        try:
            if "gcp_service_account" in st.secrets:
                data = dict(st.secrets["gcp_service_account"])
                if "private_key" in data:
                    data["private_key"] = data["private_key"].replace("\\n", "\n")
                return data
        except Exception:
            pass
    raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if raw:
        data = json.loads(raw)
        if "private_key" in data:
            data["private_key"] = data["private_key"].replace("\\n", "\n")
        return data
    path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "private_key" in data:
            data["private_key"] = data["private_key"].replace("\\n", "\n")
        return data
    raise GoogleSheetsMemoryError("Google Sheets service account credentials are not configured.")


def _sheet_id() -> str:
    sheet_id = _get_secret("TRAVEL_MEMORY_SHEET_ID") or _get_secret("GOOGLE_SHEET_ID")
    if not sheet_id:
        raise GoogleSheetsMemoryError("TRAVEL_MEMORY_SHEET_ID is not configured in Streamlit secrets or environment variables.")
    return str(sheet_id).strip()


def _client():
    if gspread is None:
        raise GoogleSheetsMemoryError("Missing dependency: install gspread and google-auth.")
    return gspread.service_account_from_dict(_service_account_info())


def _worksheet():
    try:
        spreadsheet = _client().open_by_key(_sheet_id())
    except Exception as e:
        raise GoogleSheetsMemoryError(f"Could not open Google Sheet. Check the sheet ID and service account sharing. Details: {e}") from e
    try:
        ws = spreadsheet.worksheet(SHEET_NAME)
    except Exception:
        try:
            ws = spreadsheet.add_worksheet(title=SHEET_NAME, rows=1000, cols=len(HEADERS))
        except Exception as e:
            raise GoogleSheetsMemoryError(f"Could not create worksheet '{SHEET_NAME}'. Details: {e}") from e
    _ensure_headers(ws)
    return ws


def _ensure_headers(ws) -> None:
    try:
        current = ws.row_values(1)
        if current[: len(HEADERS)] != HEADERS:
            ws.update("A1:K1", [HEADERS])
    except Exception as e:
        raise GoogleSheetsMemoryError(f"Could not verify memory sheet headers. Details: {e}") from e


def _records() -> List[Dict[str, Any]]:
    ws = _worksheet()
    try:
        return ws.get_all_records(expected_headers=HEADERS)
    except TypeError:
        return ws.get_all_records()
    except Exception as e:
        raise GoogleSheetsMemoryError(f"Could not read saved profiles. Details: {e}") from e


def _profile_from_record(record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "profile_id": str(record.get("profile_id", "")),
        "first_name": str(record.get("first_name", "")),
        "last_name": str(record.get("last_name", "")),
        "name_key": str(record.get("name_key", "")),
        "profile_summary": str(record.get("profile_summary", "")),
        "core_answers": _json_loads(record.get("core_answers_json"), {}),
        "adaptive_answers": _json_loads(record.get("adaptive_answers_json"), {}),
        "feedback_events": _json_loads(record.get("feedback_events_json"), []),
        "created_at": str(record.get("created_at", "")),
        "updated_at": str(record.get("updated_at", "")),
        "is_deleted": str(record.get("is_deleted", "")).strip().upper() == "TRUE",
    }


def list_profiles(first_name: str, last_name: str) -> List[Dict[str, Any]]:
    key = normalize_name_key(first_name, last_name)
    rows = [_profile_from_record(r) for r in _records()]
    matches = [r for r in rows if r.get("name_key") == key and not r.get("is_deleted")]
    matches.sort(key=lambda r: r.get("updated_at") or r.get("created_at") or "", reverse=True)
    return matches


def load_profile(profile_id: str) -> Optional[Dict[str, Any]]:
    for record in _records():
        profile = _profile_from_record(record)
        if profile.get("profile_id") == profile_id and not profile.get("is_deleted"):
            return profile
    return None


def save_profile(
    first_name: str,
    last_name: str,
    profile_summary: str,
    core_answers: Dict[str, Any],
    adaptive_answers: Dict[str, Any],
    feedback_events: List[Dict[str, Any]],
) -> str:
    first = (first_name or "").strip()
    last = (last_name or "").strip()
    if not first or not last:
        raise GoogleSheetsMemoryError("First name and last name are required before saving a preference profile.")
    ws = _worksheet()
    now = _now_iso()
    profile_id = str(uuid.uuid4())
    row = [
        profile_id,
        first,
        last,
        normalize_name_key(first, last),
        profile_summary,
        _json_dumps(core_answers),
        _json_dumps(adaptive_answers),
        json.dumps(feedback_events or [], ensure_ascii=False),
        now,
        now,
        "FALSE",
    ]
    try:
        ws.append_row(row, value_input_option="RAW")
    except Exception as e:
        raise GoogleSheetsMemoryError(f"Could not save profile to Google Sheets. Details: {e}") from e
    return profile_id


def delete_profile(profile_id: str) -> bool:
    ws = _worksheet()
    try:
        values = ws.get_all_values()
    except Exception as e:
        raise GoogleSheetsMemoryError(f"Could not read sheet before deleting profile. Details: {e}") from e
    if not values:
        return False
    header = values[0]
    try:
        profile_col = header.index("profile_id") + 1
        deleted_col = header.index("is_deleted") + 1
        updated_col = header.index("updated_at") + 1
    except ValueError as e:
        raise GoogleSheetsMemoryError("Memory sheet headers are missing required columns.") from e
    for row_number, row in enumerate(values[1:], start=2):
        if len(row) >= profile_col and row[profile_col - 1] == profile_id:
            try:
                ws.update_cell(row_number, deleted_col, "TRUE")
                ws.update_cell(row_number, updated_col, _now_iso())
                return True
            except Exception as e:
                raise GoogleSheetsMemoryError(f"Could not delete profile. Details: {e}") from e
    return False
