import hmac
import os
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, Response, g, jsonify, request, send_from_directory
from supabase import Client, create_client

load_dotenv(Path(__file__).with_name(".env"))

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

MAX_CAPACITY = 10000
MAX_ANNOUNCEMENT_LEN = 1000
MAX_LOCATION_LEN = 160
MAX_DESCRIPTION_LEN = 1000
VALID_STATUSES = {"open", "closed", "cancelled"}
VALID_ROLES = {"attendee", "organizer"}
VALID_CATEGORIES = ("Workshop", "Social", "Sports", "Music", "Career", "Academic", "Other")
CATEGORY_LOOKUP = {c.lower(): c for c in VALID_CATEGORIES}
EVENT_METADATA_FIELDS = ("starts_at", "ends_at", "location", "description", "category")
ACCESS_COOKIE = "cc_access_token"
REFRESH_COOKIE = "cc_refresh_token"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB max request body
app.config["RATE_LIMIT_ENABLED"] = True

_rate_lock = threading.Lock()
_rate_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _get_env(*names: str, required: bool = True) -> str | None:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    if required:
        raise RuntimeError(f"Missing required environment variable: {' or '.join(names)}")
    return None


def _cookie_secure() -> bool:
    return os.environ.get("FLASK_COOKIE_SECURE", "").lower() in {"1", "true", "yes"}


def _show_public_emails() -> bool:
    return os.environ.get("SHOW_PUBLIC_EMAILS", "0").lower() in {"1", "true", "yes"}


def _organizer_invite_code() -> str:
    return (os.environ.get("ORGANIZER_INVITE_CODE") or "").strip()


def _client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def _check_rate_limit(bucket: str, limit: int, window_seconds: int):
    if not app.config.get("RATE_LIMIT_ENABLED", True):
        return None
    now = time.monotonic()
    key = (bucket, _client_ip())
    cutoff = now - window_seconds
    with _rate_lock:
        entries = _rate_buckets[key]
        while entries and entries[0] <= cutoff:
            entries.popleft()
        if len(entries) >= limit:
            retry_after = max(1, int(entries[0] + window_seconds - now))
            resp, status = _error(
                "Too many attempts. Please wait a moment and try again.", 429
            )
            resp.headers["Retry-After"] = str(retry_after)
            return resp, status
        entries.append(now)
    return None


def _mask_email(email: str | None) -> str:
    if not email or "@" not in email:
        return email or "unknown"
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return f"•••@{domain}"
    return f"{local[0]}•••@{domain}"


def _visible_email(email: str | None, *, viewer_id: str | None, owner_id: str | None, is_privileged: bool = False) -> str:
    if not email:
        return "unknown"
    if _show_public_emails() or is_privileged or (viewer_id and owner_id and viewer_id == owner_id):
        return email
    return _mask_email(email)


try:
    SUPABASE_URL = _get_env("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL")
    SUPABASE_PUBLISHABLE_KEY = _get_env(
        "SUPABASE_PUBLISHABLE_KEY", "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"
    )
    supabase: Client | None = create_client(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY)
    startup_error = None
except Exception as error:  # keep the app importable so errors are visible at startup
    SUPABASE_URL = None
    SUPABASE_PUBLISHABLE_KEY = None
    supabase = None
    startup_error = error

# Writes need a role that RLS allows to modify rows. Use the secret/service key
# when provided (never expose it to the browser); otherwise fall back to the
# publishable client and surface the RLS error clearly.
_secret_key = _get_env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY", required=False)
write_supabase: Client | None = supabase
if supabase is not None and _secret_key and SUPABASE_URL:
    try:
        write_supabase = create_client(SUPABASE_URL, _secret_key)
    except Exception:
        write_supabase = supabase
HAS_WRITE_KEY = bool(_secret_key)


class ProfileConflictError(Exception):
    """Raised when an auth user's email collides with an unlinked profile row."""


def _new_auth_client() -> Client:
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise RuntimeError(f"Supabase configuration error: {startup_error}")
    return create_client(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _parse_uuid(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        return str(uuid.UUID(raw))
    except ValueError:
        return None


def _parse_capacity(value: object) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        return None
    if parsed < 1 or parsed > MAX_CAPACITY:
        return None
    return parsed


def _parse_email(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    email = value.strip().lower()
    if not email or len(email) > 254 or not EMAIL_RE.match(email):
        return None
    return email


def _parse_iso_datetime(value: object) -> tuple[str | None, bool]:
    """Return (utc_iso_or_none, is_valid). Empty/None clears the field."""
    if value is None:
        return None, True
    if not isinstance(value, str):
        return None, False
    raw = value.strip()
    if not raw:
        return None, True
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None, False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat(), True


def _parse_optional_text(value: object, max_len: int, label: str) -> tuple[str | None, str | None]:
    if value is None:
        return None, None
    if not isinstance(value, str):
        return None, f"{label} must be text."
    cleaned = value.strip()
    if not cleaned:
        return None, None
    if len(cleaned) > max_len:
        return None, f"{label} must be {max_len} characters or fewer."
    return cleaned, None


def _parse_category(value: object) -> tuple[str | None, bool]:
    if value is None:
        return "Other", True
    if not isinstance(value, str):
        return None, False
    raw = value.strip().lower()
    if not raw:
        return "Other", True
    matched = CATEGORY_LOOKUP.get(raw)
    if not matched:
        return None, False
    return matched, True


def _extract_event_metadata(payload: dict, *, is_create: bool) -> tuple[dict, str | None]:
    meta: dict = {}
    if is_create or "starts_at" in payload:
        starts_at, ok = _parse_iso_datetime(payload.get("starts_at"))
        if not ok:
            return {}, "Start date/time must be a valid ISO date."
        if is_create or "starts_at" in payload:
            meta["starts_at"] = starts_at
    if is_create or "ends_at" in payload:
        ends_at, ok = _parse_iso_datetime(payload.get("ends_at"))
        if not ok:
            return {}, "End date/time must be a valid ISO date."
        meta["ends_at"] = ends_at
    if is_create or "location" in payload:
        location, err = _parse_optional_text(payload.get("location"), MAX_LOCATION_LEN, "Location")
        if err:
            return {}, err
        meta["location"] = location
    if is_create or "description" in payload:
        description, err = _parse_optional_text(
            payload.get("description"), MAX_DESCRIPTION_LEN, "Description"
        )
        if err:
            return {}, err
        meta["description"] = description
    if is_create or "category" in payload:
        category, ok = _parse_category(payload.get("category"))
        if not ok:
            return {}, f"Category must be one of: {', '.join(VALID_CATEGORIES)}."
        meta["category"] = category

    if meta.get("starts_at") and meta.get("ends_at"):
        if datetime.fromisoformat(meta["ends_at"]) <= datetime.fromisoformat(meta["starts_at"]):
            return {}, "End date/time must be after the start date/time."
    return meta, None


def _is_missing_column_error(error: Exception) -> bool:
    code = getattr(error, "code", None)
    message = str(getattr(error, "message", None) or error).lower()
    return code in {"PGRST204", "42703"} or "could not find the" in message and "column" in message


def _ics_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _format_ics_dt(iso_str: str) -> str:
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(timezone.utc)
    return dt.strftime("%Y%m%dT%H%M%SZ")


def _set_auth_cookies(response, session) -> None:
    secure = _cookie_secure()
    max_age = getattr(session, "expires_in", None) or 3600
    response.set_cookie(
        ACCESS_COOKIE,
        session.access_token,
        httponly=True,
        samesite="Lax",
        secure=secure,
        path="/",
        max_age=max_age,
    )
    if getattr(session, "refresh_token", None):
        response.set_cookie(
            REFRESH_COOKIE,
            session.refresh_token,
            httponly=True,
            samesite="Lax",
            secure=secure,
            path="/",
            max_age=60 * 60 * 24 * 30,
        )


def _clear_auth_cookies(response) -> None:
    secure = _cookie_secure()
    response.delete_cookie(ACCESS_COOKIE, path="/", samesite="Lax", secure=secure, httponly=True)
    response.delete_cookie(REFRESH_COOKIE, path="/", samesite="Lax", secure=secure, httponly=True)


@app.after_request
def _apply_refreshed_session(response):
    refreshed = getattr(g, "_refreshed_session", None)
    if refreshed is not None:
        _set_auth_cookies(response, refreshed)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if _cookie_secure():
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    if request.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def _extract_tokens() -> tuple[str | None, str | None]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token, None
    return request.cookies.get(ACCESS_COOKIE), request.cookies.get(REFRESH_COOKIE)


def _auth_user_role(auth_user, preferred_role: str | None = None) -> str:
    if preferred_role in VALID_ROLES:
        return preferred_role
    meta = getattr(auth_user, "user_metadata", None) or {}
    meta_role = meta.get("role") if isinstance(meta, dict) else None
    if meta_role in VALID_ROLES:
        return meta_role
    return "attendee"


def _ensure_user_profile(auth_user, preferred_role: str | None = None) -> dict:
    user_id = auth_user.id
    email = (auth_user.email or "").strip().lower()
    role = _auth_user_role(auth_user, preferred_role)

    existing_by_id = (
        supabase.table("users").select("id,email,role").eq("id", user_id).limit(1).execute().data
    )
    if existing_by_id:
        return existing_by_id[0]

    if email:
        existing_by_email = (
            supabase.table("users").select("id,email,role").eq("email", email).limit(1).execute().data
        )
        if existing_by_email:
            raise ProfileConflictError(
                "This email already exists as a demo profile without a login account. "
                "Please sign up with a different email."
            )

    result = (
        write_supabase.table("users")
        .insert({"id": user_id, "email": email, "role": role})
        .execute()
    )
    if result.data:
        return result.data[0]
    return {"id": user_id, "email": email, "role": role}


def _authenticate_request():
    if supabase is None:
        return None, _error(f"Supabase configuration error: {startup_error}", 500)

    access_token, refresh_token = _extract_tokens()
    if not access_token and not refresh_token:
        return None, _error("Authentication required. Please sign in.", 401)

    auth_user = None
    refreshed_session = None

    try:
        auth_client = _new_auth_client()
        if access_token:
            try:
                user_resp = auth_client.auth.get_user(access_token)
                auth_user = getattr(user_resp, "user", None)
            except Exception:
                auth_user = None

        if auth_user is None and refresh_token:
            try:
                refresh_resp = auth_client.auth.refresh_session(refresh_token)
                refreshed_session = getattr(refresh_resp, "session", None)
                auth_user = getattr(refresh_resp, "user", None)
                if auth_user is None and refreshed_session is not None:
                    auth_user = getattr(refreshed_session, "user", None)
            except Exception:
                auth_user = None
    except Exception as error:
        return None, _error(f"Authentication service error: {error}", 500)

    if auth_user is None:
        resp, status = _error("Your session has expired. Please sign in again.", 401)
        _clear_auth_cookies(resp)
        return None, (resp, status)

    try:
        profile = _ensure_user_profile(auth_user)
    except ProfileConflictError as error:
        resp, status = _error(str(error), 409)
        _clear_auth_cookies(resp)
        return None, (resp, status)
    except Exception as error:
        return None, _db_error(error)

    if refreshed_session is not None:
        g._refreshed_session = refreshed_session

    return profile, None


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        profile, err = _authenticate_request()
        if err is not None:
            return err
        g.current_user = profile
        return fn(*args, **kwargs)

    return wrapper


def _auth_error(error: Exception, fallback_status: int = 400):
    message = str(getattr(error, "message", None) or error)
    lower = message.lower()
    if "invalid login credentials" in lower:
        return _error("Invalid email or password.", 401)
    if "email not confirmed" in lower:
        return _error("Please confirm your email address before signing in.", 403)
    if "already registered" in lower or "already exists" in lower:
        return _error("An account with this email already exists.", 409)
    if "password" in lower and ("least" in lower or "short" in lower or "weak" in lower):
        return _error(message, 422)
    return _error(message, fallback_status)


def _announcements_client() -> Client | None:
    """Use the server write client so RLS-protected announcements are readable
    after Flask enforces auth and event-membership checks."""
    return write_supabase if HAS_WRITE_KEY and write_supabase is not None else supabase


def _fetch_announcement_counts() -> tuple[dict[str, int], bool]:
    client = _announcements_client()
    try:
        rows = client.table("announcements").select("event_id").execute().data or []
    except Exception as error:
        if _is_missing_table_error(error):
            return {}, False
        raise
    counts: dict[str, int] = {}
    for row in rows:
        event_id = row.get("event_id")
        if event_id:
            counts[event_id] = counts.get(event_id, 0) + 1
    return counts, True


def _fetch_saved_events(user_id: str | None) -> tuple[set[str], bool]:
    if not user_id:
        return set(), True
    client = _announcements_client()
    try:
        rows = (
            client.table("saved_events")
            .select("event_id")
            .eq("user_id", user_id)
            .execute()
            .data
            or []
        )
    except Exception as error:
        if _is_missing_table_error(error):
            return set(), False
        raise
    return {row["event_id"] for row in rows if row.get("event_id")}, True


def _fetch_waitlist() -> tuple[dict[str, list[dict]], bool]:
    client = _announcements_client()
    try:
        rows = (
            client.table("waitlist")
            .select("id,event_id,user_id,created_at")
            .order("created_at")
            .execute()
            .data
            or []
        )
    except Exception as error:
        if _is_missing_table_error(error):
            return {}, False
        raise
    by_event: dict[str, list[dict]] = {}
    for row in rows:
        ev_id = row.get("event_id")
        if ev_id:
            by_event.setdefault(ev_id, []).append(row)
    return by_event, True


def _fetch_all(current_user_id: str | None = None):
    """Load users, events and registrations and compose the event feed."""
    users = supabase.table("users").select("id,email,role").order("email").execute().data or []
    events = supabase.table("events").select("*").execute().data or []
    registrations = (
        supabase.table("registrations").select("id,user_id,event_id,created_at").execute().data or []
    )
    ann_counts, announcements_ready = _fetch_announcement_counts()
    saved_ids, saved_ready = _fetch_saved_events(current_user_id)
    waitlist_by_event, waitlist_ready = _fetch_waitlist()

    users_by_id = {u["id"]: u for u in users}
    regs_by_event: dict[str, list[dict]] = {}
    for reg in registrations:
        regs_by_event.setdefault(reg["event_id"], []).append(reg)

    metadata_ready = bool(
        not events
        or any(field in events[0] for field in EVENT_METADATA_FIELDS)
    )

    composed = []
    for event in events:
        is_host = bool(current_user_id and current_user_id == event.get("organizer_id"))
        regs = sorted(
            regs_by_event.get(event["id"], []),
            key=lambda r: r.get("created_at") or "",
            reverse=True,
        )
        attendees = []
        for reg in regs:
            user = users_by_id.get(reg["user_id"], {})
            attendees.append(
                {
                    "registration_id": reg["id"],
                    "user_id": reg["user_id"],
                    "email": _visible_email(
                        user.get("email"),
                        viewer_id=current_user_id,
                        owner_id=reg["user_id"],
                        is_privileged=is_host,
                    ),
                    "role": user.get("role", ""),
                    "registered_at": reg.get("created_at"),
                }
            )
        wl_rows = sorted(
            waitlist_by_event.get(event["id"], []),
            key=lambda r: r.get("created_at") or "",
        )
        waitlist_entries = []
        my_wl_pos = None
        for idx, entry in enumerate(wl_rows, start=1):
            wuser = users_by_id.get(entry["user_id"], {})
            if current_user_id and entry["user_id"] == current_user_id:
                my_wl_pos = idx
            waitlist_entries.append(
                {
                    "waitlist_id": entry["id"],
                    "user_id": entry["user_id"],
                    "email": wuser.get("email", "unknown"),
                    "position": idx,
                    "joined_at": entry.get("created_at"),
                }
            )
        capacity = event.get("capacity") or 0
        registered = len(regs)
        spots_left = max(capacity - registered, 0) if capacity else None
        organizer = users_by_id.get(event.get("organizer_id"), {})
        status = event.get("status") or "open"
        is_full = capacity > 0 and registered >= capacity
        effective_status = "full" if status == "open" and is_full else status
        composed.append(
            {
                **event,
                "category": event.get("category") or "Other",
                "starts_at": event.get("starts_at"),
                "ends_at": event.get("ends_at"),
                "location": event.get("location"),
                "description": event.get("description"),
                "organizer_email": organizer.get("email", "unknown"),
                "organizer_role": organizer.get("role", ""),
                "registered_count": registered,
                "spots_left": spots_left,
                "is_full": is_full,
                "effective_status": effective_status,
                "is_saved": event["id"] in saved_ids,
                "saved_ready": saved_ready,
                "waitlist_count": len(wl_rows),
                "is_waitlisted": my_wl_pos is not None,
                "waitlist_position": my_wl_pos,
                "waitlist_ready": waitlist_ready,
                "waitlist": waitlist_entries if current_user_id == event.get("organizer_id") else [],
                "metadata_ready": metadata_ready,
                "announcement_count": ann_counts.get(event["id"], 0),
                "announcements_ready": announcements_ready,
                "attendees": attendees,
            }
        )

    def _sort_key(e):
        starts = e.get("starts_at") or "9999-12-31T23:59:59+00:00"
        return (e["effective_status"] != "open", starts, e["title"].lower())

    composed.sort(key=_sort_key)
    return users, users_by_id, composed


def _is_missing_rpc_error(error: Exception) -> bool:
    code = getattr(error, "code", None)
    message = str(getattr(error, "message", None) or error).lower()
    return code in {"PGRST202", "42883"} or "could not find the function" in message


def _is_missing_table_error(error: Exception) -> bool:
    code = getattr(error, "code", None)
    message = str(getattr(error, "message", None) or error).lower()
    return (
        code in {"PGRST205", "42P01"}
        or "could not find the table" in message
        or "does not exist" in message
    )


def _user_can_view_event_announcements(event_id: str, event: dict, user_id: str) -> bool:
    if event.get("organizer_id") == user_id:
        return True
    reg = (
        supabase.table("registrations")
        .select("id")
        .eq("event_id", event_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
        .data
    )
    return bool(reg)


def _db_error(error: Exception):
    message = getattr(error, "message", None) or str(error)
    code = getattr(error, "code", None)
    if code == "42501" or "row-level security" in str(message).lower():
        return _error(
            "This action is blocked by Supabase row-level security for the current API key. "
            "Set SUPABASE_SERVICE_ROLE_KEY on the server (or add an RLS policy for the "
            "authenticated role) to enable writes.",
            403,
        )
    if code == "23505":
        return _error("You are already registered for this event.", 409)
    if code == "22P02":
        return _error("Invalid identifier format.", 400)
    if code == "P0002":
        return _error("Event not found.", 404)
    if code in {"P0001", "P0003"}:
        return _error(str(message), 409)
    return _error(str(message), 500)


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/assets/<path:filename>")
def assets(filename: str):
    return send_from_directory(FRONTEND_DIR / "assets", filename)


# ---------------------------------------------------------------------------
# Auth API (Supabase Auth)
# ---------------------------------------------------------------------------


@app.route("/api/auth/me")
@require_auth
def api_auth_me():
    return jsonify({"user": g.current_user, "writes_enabled": HAS_WRITE_KEY})


@app.route("/api/auth/signup", methods=["POST"])
def api_auth_signup():
    if supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    limited = _check_rate_limit("signup", limit=10, window_seconds=15 * 60)
    if limited is not None:
        return limited

    payload = request.get_json(silent=True) or {}
    email = _parse_email(payload.get("email"))
    password = payload.get("password") if isinstance(payload.get("password"), str) else ""
    role = payload.get("role") if isinstance(payload.get("role"), str) else "attendee"
    role = role.strip().lower()

    if not email:
        return _error("Please enter a valid email address.", 422)
    if len(password) < 6:
        return _error("Password must be at least 6 characters.", 422)
    if role not in VALID_ROLES:
        return _error("Role must be attendee or organizer.", 422)

    required_code = _organizer_invite_code()
    if role == "organizer" and required_code:
        provided_code = (
            payload.get("invite_code").strip()
            if isinstance(payload.get("invite_code"), str)
            else ""
        )
        if not provided_code or not hmac.compare_digest(provided_code, required_code):
            return _error("A valid organizer invite code is required.", 403)

    try:
        existing_demo = (
            supabase.table("users").select("id").eq("email", email).limit(1).execute().data
        )
        if existing_demo:
            return _error(
                "This email already exists as a demo profile. Please sign up with a different email.",
                409,
            )

        auth_client = _new_auth_client()
        auth_resp = auth_client.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {"data": {"role": role}},
            }
        )
    except Exception as error:
        return _auth_error(error, 400)

    auth_user = getattr(auth_resp, "user", None)
    session = getattr(auth_resp, "session", None)
    if auth_user is None:
        return _error("Could not create account. Please try again.", 500)

    # Supabase returns an empty identities list when confirmation is enabled and the email exists.
    identities = getattr(auth_user, "identities", None)
    if isinstance(identities, list) and len(identities) == 0:
        return _error("An account with this email already exists.", 409)

    try:
        profile = _ensure_user_profile(auth_user, preferred_role=role)
    except ProfileConflictError as error:
        return _error(str(error), 409)
    except Exception as error:
        return _db_error(error)

    if session is None:
        return (
            jsonify(
                {
                    "user": None,
                    "requires_confirmation": True,
                    "message": "Account created! Check your email to confirm your address, then sign in.",
                }
            ),
            201,
        )

    response = jsonify(
        {
            "user": profile,
            "requires_confirmation": False,
            "writes_enabled": HAS_WRITE_KEY,
        }
    )
    _set_auth_cookies(response, session)
    return response, 201


@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    if supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    limited = _check_rate_limit("login", limit=20, window_seconds=5 * 60)
    if limited is not None:
        return limited

    payload = request.get_json(silent=True) or {}
    email = _parse_email(payload.get("email"))
    password = payload.get("password") if isinstance(payload.get("password"), str) else ""

    if not email or not password:
        return _error("Email and password are required.", 422)

    try:
        auth_client = _new_auth_client()
        auth_resp = auth_client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as error:
        return _auth_error(error, 401)

    auth_user = getattr(auth_resp, "user", None)
    session = getattr(auth_resp, "session", None)
    if auth_user is None or session is None:
        return _error("Invalid email or password.", 401)

    try:
        profile = _ensure_user_profile(auth_user)
    except ProfileConflictError as error:
        return _error(str(error), 409)
    except Exception as error:
        return _db_error(error)

    response = jsonify({"user": profile, "writes_enabled": HAS_WRITE_KEY})
    _set_auth_cookies(response, session)
    return response


@app.route("/api/auth/logout", methods=["POST"])
def api_auth_logout():
    access_token, _ = _extract_tokens()
    if access_token and supabase is not None:
        try:
            auth_client = _new_auth_client()
            auth_client.auth.sign_out()
        except Exception:
            pass
    response = jsonify({"logged_out": True})
    _clear_auth_cookies(response)
    return response


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "database": supabase is not None,
            "writes_enabled": HAS_WRITE_KEY,
            "auth_enabled": supabase is not None,
            "organizer_invite_required": bool(_organizer_invite_code()),
        }
    )


@app.route("/api/users")
@require_auth
def api_users():
    try:
        rows = supabase.table("users").select("id,email,role").order("email").execute().data or []
        viewer_id = g.current_user["id"]
        users = [
            {
                **u,
                "email": _visible_email(u.get("email"), viewer_id=viewer_id, owner_id=u.get("id")),
            }
            for u in rows
        ]
    except Exception as error:
        return _db_error(error)
    return jsonify({"users": users, "writes_enabled": HAS_WRITE_KEY})


@app.route("/api/events")
@require_auth
def api_events():
    try:
        viewer_id = g.current_user["id"]
        users, _, events = _fetch_all(current_user_id=viewer_id)
        masked_users = [
            {
                **u,
                "email": _visible_email(u.get("email"), viewer_id=viewer_id, owner_id=u.get("id")),
            }
            for u in users
        ]
    except Exception as error:
        return _db_error(error)
    return jsonify(
        {
            "events": events,
            "users": masked_users,
            "categories": list(VALID_CATEGORIES),
            "current_user": g.current_user,
            "writes_enabled": HAS_WRITE_KEY,
        }
    )


@app.route("/api/events", methods=["POST"])
@require_auth
def api_create_event():
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    current_user = g.current_user
    if current_user.get("role") != "organizer":
        return _error("Only organizers can create events.", 403)

    payload = request.get_json(silent=True) or {}
    title = (payload.get("title") or "").strip() if isinstance(payload.get("title"), str) else ""
    capacity = _parse_capacity(payload.get("capacity"))

    if len(title) < 3 or len(title) > 120:
        return _error("Title must be between 3 and 120 characters.", 422)
    if capacity is None:
        return _error(f"Capacity must be a whole number between 1 and {MAX_CAPACITY}.", 422)

    meta, meta_error = _extract_event_metadata(payload, is_create=True)
    if meta_error:
        return _error(meta_error, 422)

    row = {
        "title": title,
        "capacity": capacity,
        "organizer_id": current_user["id"],
        "status": "open",
        **{k: v for k, v in meta.items() if v is not None},
    }

    try:
        try:
            result = write_supabase.table("events").insert(row).execute()
        except Exception as insert_error:
            if not _is_missing_column_error(insert_error):
                raise
            has_non_default_meta = any(
                meta.get(f) is not None and not (f == "category" and meta.get(f) == "Other")
                for f in EVENT_METADATA_FIELDS
            )
            if has_non_default_meta:
                return _error(
                    "Event date, location, description, and category columns aren't set up yet. "
                    "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                    503,
                )
            base_row = {
                "title": title,
                "capacity": capacity,
                "organizer_id": current_user["id"],
                "status": "open",
            }
            result = write_supabase.table("events").insert(base_row).execute()
        created = result.data[0] if result.data else None
    except Exception as error:
        return _db_error(error)
    return jsonify({"event": created}), 201


@app.route("/api/events/<event_id>", methods=["PATCH"])
@require_auth
def api_update_event(event_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)

    payload = request.get_json(silent=True) or {}
    updates = {}
    if "title" in payload:
        title = (payload.get("title") or "").strip() if isinstance(payload.get("title"), str) else ""
        if len(title) < 3 or len(title) > 120:
            return _error("Title must be between 3 and 120 characters.", 422)
        updates["title"] = title
    if "capacity" in payload:
        capacity = _parse_capacity(payload.get("capacity"))
        if capacity is None:
            return _error(f"Capacity must be a whole number between 1 and {MAX_CAPACITY}.", 422)
        updates["capacity"] = capacity
    if "status" in payload:
        status = payload.get("status")
        if status not in VALID_STATUSES:
            return _error("Status must be open, closed or cancelled.", 422)
        updates["status"] = status

    meta, meta_error = _extract_event_metadata(payload, is_create=False)
    if meta_error:
        return _error(meta_error, 422)
    updates.update(meta)

    if not updates:
        return _error("Nothing to update.", 422)

    try:
        existing = (
            supabase.table("events")
            .select("*")
            .eq("id", normalized_event_id)
            .limit(1)
            .execute()
            .data
        )
        if not existing:
            return _error("Event not found.", 404)
        ev = existing[0]
        if ev.get("organizer_id") != g.current_user["id"]:
            return _error("Only the organizer who created this event can edit it.", 403)
        final_start = updates.get("starts_at", ev.get("starts_at"))
        final_end = updates.get("ends_at", ev.get("ends_at"))
        if final_start and final_end:
            s_dt, s_ok = _parse_iso_datetime(final_start)
            e_dt, e_ok = _parse_iso_datetime(final_end)
            if s_ok and e_ok and s_dt and e_dt:
                if datetime.fromisoformat(e_dt) <= datetime.fromisoformat(s_dt):
                    return _error("End date/time must be after the start date/time.", 422)
        if "capacity" in updates:
            regs = (
                supabase.table("registrations")
                .select("id")
                .eq("event_id", normalized_event_id)
                .execute()
                .data
                or []
            )
            if updates["capacity"] < len(regs):
                return _error(
                    f"Capacity cannot be less than the current {len(regs)} registration(s).",
                    409,
                )
        try:
            result = (
                write_supabase.table("events").update(updates).eq("id", normalized_event_id).execute()
            )
        except Exception as update_error:
            if not _is_missing_column_error(update_error):
                raise
            return _error(
                "Event metadata columns aren't set up yet. "
                "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                503,
            )
    except Exception as error:
        return _db_error(error)
    return jsonify({"event": result.data[0] if result.data else None})


@app.route("/api/events/<event_id>", methods=["DELETE"])
@require_auth
def api_delete_event(event_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)

    try:
        existing = (
            supabase.table("events")
            .select("id,organizer_id")
            .eq("id", normalized_event_id)
            .limit(1)
            .execute()
            .data
        )
        if not existing:
            return _error("Event not found.", 404)
        if existing[0].get("organizer_id") != g.current_user["id"]:
            return _error("Only the organizer who created this event can delete it.", 403)
        try:
            write_supabase.table("events").delete().eq("id", normalized_event_id).execute()
        except Exception as delete_error:
            if getattr(delete_error, "code", None) != "23503":
                raise
            # Fallback if the FK does not yet have ON DELETE CASCADE.
            write_supabase.table("registrations").delete().eq(
                "event_id", normalized_event_id
            ).execute()
            write_supabase.table("events").delete().eq("id", normalized_event_id).execute()
    except Exception as error:
        return _db_error(error)
    return jsonify({"deleted": True})


@app.route("/api/events/<event_id>/register", methods=["POST"])
@require_auth
def api_register(event_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)

    user_id = g.current_user["id"]

    try:
        if HAS_WRITE_KEY:
            try:
                rpc_result = write_supabase.rpc(
                    "register_for_event",
                    {"p_event_id": normalized_event_id, "p_user_id": user_id},
                ).execute()
                registration = (
                    rpc_result.data[0]
                    if isinstance(rpc_result.data, list) and rpc_result.data
                    else rpc_result.data
                )
                return jsonify({"registration": registration}), 201
            except Exception as rpc_error:
                if not _is_missing_rpc_error(rpc_error):
                    return _db_error(rpc_error)

        # Fallback when the atomic RPC migration has not been applied yet (or read-only mode).
        events = (
            supabase.table("events").select("*").eq("id", normalized_event_id).limit(1).execute().data
        )
        if not events:
            return _error("Event not found.", 404)
        event = events[0]
        if (event.get("status") or "open") != "open":
            return _error("Registration is closed for this event.", 409)

        existing = (
            supabase.table("registrations")
            .select("id")
            .eq("event_id", normalized_event_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
            .data
        )
        if existing:
            return _error("You are already registered for this event.", 409)

        regs = (
            supabase.table("registrations")
            .select("id")
            .eq("event_id", normalized_event_id)
            .execute()
            .data
            or []
        )
        capacity = event.get("capacity") or 0
        if capacity and len(regs) >= capacity:
            return _error("This event is full.", 409)

        result = (
            write_supabase.table("registrations")
            .insert({"event_id": normalized_event_id, "user_id": user_id})
            .execute()
        )
    except Exception as error:
        return _db_error(error)
    return jsonify({"registration": result.data[0] if result.data else None}), 201


@app.route("/api/events/<event_id>/register", methods=["DELETE"])
@require_auth
def api_unregister_self(event_id: str):
    return api_unregister(event_id, g.current_user["id"])


@app.route("/api/events/<event_id>/register/<user_id>", methods=["DELETE"])
@require_auth
def api_unregister(event_id: str, user_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    normalized_user_id = _parse_uuid(user_id)
    if not normalized_event_id or not normalized_user_id:
        return _error("Invalid identifier format.", 400)
    if normalized_user_id != g.current_user["id"]:
        return _error("You can only cancel your own registration.", 403)

    try:
        existing = (
            supabase.table("registrations")
            .select("id")
            .eq("event_id", normalized_event_id)
            .eq("user_id", normalized_user_id)
            .limit(1)
            .execute()
            .data
        )
        if not existing:
            return _error("Registration not found.", 404)
        write_supabase.table("registrations").delete().eq("id", existing[0]["id"]).execute()

        # Auto-promote the next waitlisted attendee if a spot opened on an open event.
        promoted = False
        try:
            ev_rows = (
                supabase.table("events")
                .select("id,capacity,status")
                .eq("id", normalized_event_id)
                .limit(1)
                .execute()
                .data
            )
            if ev_rows and (ev_rows[0].get("status") or "open") == "open":
                wl_client = _announcements_client()
                next_wl = (
                    wl_client.table("waitlist")
                    .select("id,user_id")
                    .eq("event_id", normalized_event_id)
                    .order("created_at")
                    .limit(1)
                    .execute()
                    .data
                )
                if next_wl:
                    regs = (
                        supabase.table("registrations")
                        .select("id")
                        .eq("event_id", normalized_event_id)
                        .execute()
                        .data
                        or []
                    )
                    capacity = ev_rows[0].get("capacity") or 0
                    if not capacity or len(regs) < capacity:
                        wl_entry = next_wl[0]
                        write_supabase.table("registrations").insert(
                            {"event_id": normalized_event_id, "user_id": wl_entry["user_id"]}
                        ).execute()
                        wl_client.table("waitlist").delete().eq("id", wl_entry["id"]).execute()
                        promoted = True
        except Exception:
            # Never fail cancellation if waitlist isn't configured yet.
            promoted = False
    except Exception as error:
        return _db_error(error)
    return jsonify({"cancelled": True, "promoted_from_waitlist": promoted})


# ---------------------------------------------------------------------------
# Saved events (bookmarks), waitlist & calendar export
# ---------------------------------------------------------------------------


@app.route("/api/events/<event_id>/save", methods=["POST"])
@require_auth
def api_save_event(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)
    try:
        exists = (
            supabase.table("events").select("id").eq("id", normalized_event_id).limit(1).execute().data
        )
        if not exists:
            return _error("Event not found.", 404)
        client = _announcements_client()
        try:
            already = (
                client.table("saved_events")
                .select("event_id")
                .eq("event_id", normalized_event_id)
                .eq("user_id", g.current_user["id"])
                .limit(1)
                .execute()
                .data
            )
            if not already:
                client.table("saved_events").insert(
                    {"event_id": normalized_event_id, "user_id": g.current_user["id"]}
                ).execute()
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Saved events table isn't set up yet. "
                    "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                    503,
                )
            raise
    except Exception as error:
        return _db_error(error)
    return jsonify({"saved": True}), 201


@app.route("/api/events/<event_id>/save", methods=["DELETE"])
@require_auth
def api_unsave_event(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)
    try:
        client = _announcements_client()
        try:
            client.table("saved_events").delete().eq("event_id", normalized_event_id).eq(
                "user_id", g.current_user["id"]
            ).execute()
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Saved events table isn't set up yet. "
                    "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                    503,
                )
            raise
    except Exception as error:
        return _db_error(error)
    return jsonify({"saved": False})


@app.route("/api/events/<event_id>/waitlist", methods=["POST"])
@require_auth
def api_join_waitlist(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)
    user_id = g.current_user["id"]
    try:
        events = (
            supabase.table("events").select("*").eq("id", normalized_event_id).limit(1).execute().data
        )
        if not events:
            return _error("Event not found.", 404)
        event = events[0]
        if (event.get("status") or "open") != "open":
            return _error("Waitlist is only available for open events.", 409)

        reg = (
            supabase.table("registrations")
            .select("id")
            .eq("event_id", normalized_event_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
            .data
        )
        if reg:
            return _error("You are already registered for this event.", 409)

        regs = (
            supabase.table("registrations")
            .select("id")
            .eq("event_id", normalized_event_id)
            .execute()
            .data
            or []
        )
        capacity = event.get("capacity") or 0
        if not capacity or len(regs) < capacity:
            return _error("Seats are still available — you can register directly.", 409)

        client = _announcements_client()
        try:
            existing = (
                client.table("waitlist")
                .select("id")
                .eq("event_id", normalized_event_id)
                .eq("user_id", user_id)
                .limit(1)
                .execute()
                .data
            )
            if existing:
                return _error("You are already on the waitlist for this event.", 409)
            client.table("waitlist").insert(
                {"event_id": normalized_event_id, "user_id": user_id}
            ).execute()
            wl_rows = (
                client.table("waitlist")
                .select("user_id,created_at")
                .eq("event_id", normalized_event_id)
                .order("created_at")
                .execute()
                .data
                or []
            )
            position = next(
                (i for i, r in enumerate(wl_rows, start=1) if r["user_id"] == user_id),
                len(wl_rows),
            )
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Waitlist table isn't set up yet. "
                    "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                    503,
                )
            raise
    except Exception as error:
        return _db_error(error)
    return jsonify({"waitlisted": True, "position": position}), 201


@app.route("/api/events/<event_id>/waitlist", methods=["DELETE"])
@require_auth
def api_leave_waitlist(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)
    try:
        client = _announcements_client()
        try:
            client.table("waitlist").delete().eq("event_id", normalized_event_id).eq(
                "user_id", g.current_user["id"]
            ).execute()
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Waitlist table isn't set up yet. "
                    "Run supabase/migrations/003_event_details_saved_waitlist.sql in Supabase SQL Editor.",
                    503,
                )
            raise
    except Exception as error:
        return _db_error(error)
    return jsonify({"waitlisted": False})


@app.route("/api/events/<event_id>/calendar.ics")
@require_auth
def api_event_calendar_ics(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)
    try:
        events = (
            supabase.table("events").select("*").eq("id", normalized_event_id).limit(1).execute().data
        )
    except Exception as error:
        return _db_error(error)
    if not events:
        return _error("Event not found.", 404)
    event = events[0]
    starts_at = event.get("starts_at")
    if not starts_at:
        return _error("This event does not have a scheduled date/time yet.", 400)

    start_dt = datetime.fromisoformat(starts_at.replace("Z", "+00:00")).astimezone(timezone.utc)
    if event.get("ends_at"):
        end_dt = datetime.fromisoformat(event["ends_at"].replace("Z", "+00:00")).astimezone(
            timezone.utc
        )
    else:
        end_dt = start_dt + timedelta(hours=1)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CampusConnect//Campus Events//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{normalized_event_id}@campusconnect.local",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%SZ')}",
        f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%SZ')}",
        f"SUMMARY:{_ics_escape(event.get('title') or 'CampusConnect Event')}",
    ]
    if event.get("location"):
        lines.append(f"LOCATION:{_ics_escape(event['location'])}")
    if event.get("description"):
        lines.append(f"DESCRIPTION:{_ics_escape(event['description'])}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    ics_body = "\r\n".join(lines) + "\r\n"

    slug = re.sub(r"[^a-z0-9]+", "-", (event.get("title") or "event").lower()).strip("-") or "event"
    return Response(
        ics_body,
        mimetype="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}.ics"'},
    )


# ---------------------------------------------------------------------------
# Announcements API (organizer -> participants chatbox)
# ---------------------------------------------------------------------------


@app.route("/api/announcements")
@require_auth
def api_announcements_inbox():
    user_id = g.current_user["id"]
    try:
        events = supabase.table("events").select("id,title,organizer_id").execute().data or []
        regs = (
            supabase.table("registrations")
            .select("event_id")
            .eq("user_id", user_id)
            .execute()
            .data
            or []
        )
        registered_event_ids = {r["event_id"] for r in regs}
        events_by_id = {e["id"]: e for e in events}
        accessible_ids = {
            e["id"]
            for e in events
            if e.get("organizer_id") == user_id or e["id"] in registered_event_ids
        }
        if not accessible_ids:
            return jsonify({"announcements": [], "announcements_ready": True})

        try:
            rows = (
                _announcements_client()
                .table("announcements")
                .select("id,event_id,author_id,message,created_at")
                .order("created_at", desc=True)
                .execute()
                .data
                or []
            )
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return jsonify({"announcements": [], "announcements_ready": False})
            raise

        users = supabase.table("users").select("id,email,role").execute().data or []
        users_by_id = {u["id"]: u for u in users}

        announcements = []
        for row in rows:
            ev_id = row.get("event_id")
            if ev_id not in accessible_ids:
                continue
            event = events_by_id.get(ev_id, {})
            author = users_by_id.get(row.get("author_id"), {})
            announcements.append(
                {
                    **row,
                    "event_title": event.get("title", "Event"),
                    "author_email": author.get("email", "unknown"),
                    "author_role": author.get("role", "organizer"),
                    "is_owner": event.get("organizer_id") == user_id,
                }
            )
    except Exception as error:
        return _db_error(error)
    return jsonify({"announcements": announcements, "announcements_ready": True})


@app.route("/api/events/<event_id>/announcements")
@require_auth
def api_event_announcements(event_id: str):
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)

    user_id = g.current_user["id"]
    try:
        events = (
            supabase.table("events")
            .select("id,title,organizer_id")
            .eq("id", normalized_event_id)
            .limit(1)
            .execute()
            .data
        )
        if not events:
            return _error("Event not found.", 404)
        event = events[0]
        is_owner = event.get("organizer_id") == user_id
        if not _user_can_view_event_announcements(normalized_event_id, event, user_id):
            return _error("Register for this event to view organizer announcements.", 403)

        try:
            rows = (
                _announcements_client()
                .table("announcements")
                .select("id,event_id,author_id,message,created_at")
                .eq("event_id", normalized_event_id)
                .order("created_at")
                .execute()
                .data
                or []
            )
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return jsonify(
                    {
                        "announcements": [],
                        "event_id": normalized_event_id,
                        "can_post": is_owner,
                        "announcements_ready": False,
                    }
                )
            raise

        users = supabase.table("users").select("id,email,role").execute().data or []
        users_by_id = {u["id"]: u for u in users}
        announcements = []
        for row in rows:
            author = users_by_id.get(row.get("author_id"), {})
            announcements.append(
                {
                    **row,
                    "event_title": event.get("title", "Event"),
                    "author_email": author.get("email", "unknown"),
                    "author_role": author.get("role", "organizer"),
                    "is_owner": is_owner,
                }
            )
    except Exception as error:
        return _db_error(error)

    return jsonify(
        {
            "announcements": announcements,
            "event_id": normalized_event_id,
            "can_post": is_owner,
            "announcements_ready": True,
        }
    )


@app.route("/api/events/<event_id>/announcements", methods=["POST"])
@require_auth
def api_create_announcement(event_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    if not normalized_event_id:
        return _error("Invalid event id.", 400)

    payload = request.get_json(silent=True) or {}
    message = (
        payload.get("message").strip() if isinstance(payload.get("message"), str) else ""
    )
    if not message:
        return _error("Announcement message cannot be empty.", 422)
    if len(message) > MAX_ANNOUNCEMENT_LEN:
        return _error(
            f"Announcement message must be {MAX_ANNOUNCEMENT_LEN} characters or fewer.",
            422,
        )

    current_user = g.current_user
    try:
        events = (
            supabase.table("events")
            .select("id,title,organizer_id")
            .eq("id", normalized_event_id)
            .limit(1)
            .execute()
            .data
        )
        if not events:
            return _error("Event not found.", 404)
        event = events[0]
        if event.get("organizer_id") != current_user["id"]:
            return _error("Only this event's organizer can post announcements.", 403)

        try:
            result = (
                write_supabase.table("announcements")
                .insert(
                    {
                        "event_id": normalized_event_id,
                        "author_id": current_user["id"],
                        "message": message,
                    }
                )
                .execute()
            )
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Announcements table is not set up yet. Run "
                    "supabase/migrations/002_announcements.sql in the Supabase SQL Editor.",
                    503,
                )
            raise

        created = result.data[0] if result.data else {}
        created.update(
            {
                "event_title": event.get("title", "Event"),
                "author_email": current_user.get("email", "unknown"),
                "author_role": current_user.get("role", "organizer"),
                "is_owner": True,
            }
        )
    except Exception as error:
        return _db_error(error)
    return jsonify({"announcement": created}), 201


@app.route("/api/events/<event_id>/announcements/<announcement_id>", methods=["DELETE"])
@require_auth
def api_delete_announcement(event_id: str, announcement_id: str):
    if write_supabase is None:
        return _error(f"Supabase configuration error: {startup_error}", 500)
    normalized_event_id = _parse_uuid(event_id)
    normalized_ann_id = _parse_uuid(announcement_id)
    if not normalized_event_id or not normalized_ann_id:
        return _error("Invalid identifier format.", 400)

    try:
        events = (
            supabase.table("events")
            .select("id,organizer_id")
            .eq("id", normalized_event_id)
            .limit(1)
            .execute()
            .data
        )
        if not events:
            return _error("Event not found.", 404)
        if events[0].get("organizer_id") != g.current_user["id"]:
            return _error("Only this event's organizer can delete announcements.", 403)

        try:
            ann_client = _announcements_client()
            existing = (
                ann_client.table("announcements")
                .select("id")
                .eq("id", normalized_ann_id)
                .eq("event_id", normalized_event_id)
                .limit(1)
                .execute()
                .data
            )
            if not existing:
                return _error("Announcement not found.", 404)
            write_supabase.table("announcements").delete().eq("id", normalized_ann_id).execute()
        except Exception as table_error:
            if _is_missing_table_error(table_error):
                return _error(
                    "Announcements table is not set up yet. Run "
                    "supabase/migrations/002_announcements.sql in the Supabase SQL Editor.",
                    503,
                )
            raise
    except Exception as error:
        return _db_error(error)
    return jsonify({"deleted": True})


if __name__ == "__main__":
    debug_enabled = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"}
    app.run(debug=debug_enabled, port=int(os.environ.get("PORT", "5001")))
